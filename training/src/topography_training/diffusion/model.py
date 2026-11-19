"""EDM-preconditioned U-Net and MultiDiffusion sampler (Karras et al. 2022)."""

from __future__ import annotations

import torch
from torch import nn
from torch.nn import functional as F

from .data import NUM_CLASSES, channels, class_start

SIGMA_DATA = 0.5
DEFAULT_ARCH = {
    "block_out_channels": [64, 128, 256, 384, 512],
    "layers_per_block": 2,
    "attention_levels": 2,
    # Class shares of each window, through learned vectors, added to the timestep
    # embedding so the class reaches every block (docs/design-record/sources-and-models.md).
    "class_embedding": False,
    # Timestep and class embedding scale and shift every norm (AdaGN, as in ADM) instead
    # of adding a bias; a stronger path for the class.
    "scale_shift": False,
    # Class channels: 13 for legend v2 runs, 19 for legend v3 (legend.py).
    "num_classes": NUM_CLASSES,
}


class Denoiser(nn.Module):
    """D(x; sigma, cond) with EDM input/output/skip scaling."""

    def __init__(self, arch: dict | None = None, conditioning: int = 1):
        super().__init__()
        arch = {**DEFAULT_ARCH, **(arch or {})}
        self.num_classes = int(arch["num_classes"])
        cond_channels, target_channels = channels(conditioning, self.num_classes)
        self.conditioning, self.target_channels = conditioning, target_channels
        from diffusers import UNet2DModel

        levels = len(arch["block_out_channels"])
        attn = arch["attention_levels"]
        self.unet = UNet2DModel(
            in_channels=target_channels + cond_channels,
            out_channels=target_channels,
            block_out_channels=tuple(arch["block_out_channels"]),
            layers_per_block=arch["layers_per_block"],
            down_block_types=tuple(
                "AttnDownBlock2D" if i >= levels - attn else "DownBlock2D" for i in range(levels)
            ),
            up_block_types=tuple(
                "AttnUpBlock2D" if i < attn else "UpBlock2D" for i in range(levels)
            ),
            attention_head_dim=64,
            norm_num_groups=32,
            class_embed_type="identity" if arch["class_embedding"] else None,
            resnet_time_scale_shift="scale_shift" if arch["scale_shift"] else "default",
        )
        self.class_embed = None
        if arch["class_embedding"]:
            self.class_embed = nn.Linear(self.num_classes, arch["block_out_channels"][0] * 4, bias=False)

    def forward(self, x, sigma, cond):
        sigma = sigma.reshape(-1, 1, 1, 1).to(x.dtype)
        s2 = sigma**2 + SIGMA_DATA**2
        c_skip = SIGMA_DATA**2 / s2
        c_out = sigma * SIGMA_DATA / s2.sqrt()
        c_in = 1 / s2.sqrt()
        c_noise = 250.0 * sigma.log().flatten()
        labels = None
        if self.class_embed is not None:  # classes are the last channels of every layout
            labels = self.class_embed(cond[:, -self.num_classes :].mean(dim=(2, 3)).to(self.class_embed.weight.dtype))
        f = self.unet(torch.cat([c_in * x, cond], dim=1), c_noise, class_labels=labels).sample
        return c_skip * x + c_out * f.to(x.dtype)


class ClassMixture(nn.Module):
    """Per-class fine-tuned denoisers behind one interface: each output cell blends the
    models of the classes around it, weighted by class shares smoothed over
    `blend_cells`, so class borders are soft. Cells of a class without its own model
    (and class 0, the guidance-dropped condition) use the base model."""

    def __init__(self, base: Denoiser, per_class: dict[int, Denoiser], blend_cells: float = 8.0):
        super().__init__()
        self.base, self.per_class = base, nn.ModuleDict({str(k): m for k, m in per_class.items()})
        self.conditioning, self.target_channels = base.conditioning, base.target_channels
        self.num_classes = base.num_classes
        self.blend_cells = blend_cells

    def forward(self, x, sigma, cond):
        n = self.num_classes
        shares = cond[:, -n:].float()
        r = max(1, int(3 * self.blend_cells))
        k = torch.exp(-torch.arange(-r, r + 1, device=x.device, dtype=torch.float32) ** 2 / (2 * self.blend_cells**2))
        k = (k / k.sum()).view(1, 1, 1, -1).repeat(n, 1, 1, 1)
        shares = F.conv2d(F.pad(shares, (r, r, 0, 0), mode="replicate"), k, groups=n)
        shares = F.conv2d(F.pad(shares, (0, 0, r, r), mode="replicate"), k.transpose(2, 3), groups=n)
        out = torch.zeros_like(x, dtype=torch.float32)
        rest = torch.ones_like(shares[:, :1])
        for c in range(1, n):
            model = self.per_class[str(c)] if str(c) in self.per_class else None
            w = shares[:, c : c + 1]
            if model is None or float(w.max()) < 1e-3:
                continue
            out += w * model(x, sigma, cond).float()
            rest -= w
        if float(rest.max()) > 1e-3:
            out += rest.clamp(min=0) * self.base(x, sigma, cond).float()
        return out.to(x.dtype)


def load_mixture(base_run, class_runs: dict[int, "Path"], device, blend_cells: float = 8.0) -> ClassMixture:
    """A ClassMixture from a base run and per-class fine-tuned runs (latest EMA weights)."""
    import json

    from safetensors.torch import load_file

    from .evaluate import _latest

    def one(run):
        config = json.loads((run / "config.json").read_text())
        m = Denoiser(config["arch"], config["conditioning"]).to(device).eval()
        m.load_state_dict(load_file(str(_latest(run)), device=str(device)))
        return m

    return ClassMixture(one(base_run), {c: one(r) for c, r in class_runs.items()}, blend_cells).to(device).eval()


def edm_loss(model, target, cond, mask, p_mean=-1.2, p_std=1.2):
    """Masked EDM loss; mask weights each target channel's known cells."""
    sigma = (torch.randn(target.shape[0], device=target.device) * p_std + p_mean).exp()
    noisy = target + torch.randn_like(target) * sigma.reshape(-1, 1, 1, 1)
    denoised = model(noisy, sigma, cond)
    weight = ((sigma**2 + SIGMA_DATA**2) / (sigma * SIGMA_DATA) ** 2).reshape(-1, 1, 1, 1)
    err = weight * (denoised.float() - target) ** 2 * mask
    return err.sum() / mask.sum().clamp(min=1)


def sigma_schedule(steps: int, sigma_min=0.002, sigma_max=80.0, rho=7.0) -> list[float]:
    i = torch.arange(steps, dtype=torch.float64)
    s = (sigma_max ** (1 / rho) + i / (steps - 1) * (sigma_min ** (1 / rho) - sigma_max ** (1 / rho))) ** rho
    return s.tolist() + [0.0]


def _weights(size: int, device) -> torch.Tensor:
    """Separable tent weights so overlapping windows blend smoothly."""
    ramp = torch.minimum(torch.arange(size) + 0.5, size - torch.arange(size) - 0.5)
    w = (ramp / ramp.max()).clamp(min=1e-3).to(device)
    return (w[:, None] * w[None, :])[None, None]


def _starts(length: int, window: int, stride: int) -> list[int]:
    if length <= window:
        return [0]
    s = list(range(0, length - window + 1, stride))
    return s if s[-1] == length - window else s + [length - window]


NOISE_TILE = 256  # starting noise is drawn per tile of the world grid, so overlaps agree


def world_noise(seed: int, r0: int, r1: int, c0: int, c1: int) -> torch.Tensor:
    """Unit starting noise [1, 1, r1 - r0, c1 - c0] for rows r0..r1 and columns c0..c1 of the
    world grid at a level's spacing: the same at a place whatever band or square draws it."""
    t = NOISE_TILE
    rows = []
    for by in range(r0 // t, -(-r1 // t)):
        tiles = []
        for bx in range(c0 // t, -(-c1 // t)):
            gen = torch.Generator(device="cpu").manual_seed((seed * 1_000_003 + by) * 1_000_033 + bx)
            tiles.append(torch.randn((t, t), generator=gen))
        rows.append(torch.cat(tiles, 1))
    y, x = r0 - r0 // t * t, c0 - c0 // t * t
    return torch.cat(rows)[y : y + r1 - r0, x : x + c1 - c0][None, None]


def plan_windows(h: int, w: int, window: int, stride: int, skip=None, guide=None):
    """Window size, boxes, the boxes not diffused (every cell in `skip`) and the guided boxes
    (some cell in `guide`; None: all) of a field. Masks are [h, w] bool arrays."""
    import numpy as np

    size = min(window, h, w)
    boxes = [(y, x) for y in _starts(h, window, stride) for x in _starts(w, window, stride)]

    def which(mask, test):
        return {b for b in boxes if test(np.asarray(mask[b[0] : b[0] + size, b[1] : b[1] + size]))}

    skipped = set() if skip is None else which(skip, np.all)
    guided = None if guide is None else which(guide, np.any)
    return size, boxes, skipped, guided


class TensorField:
    """Conditioning held as one [1, C, H, W] tensor; the field lives on its device."""

    def __init__(self, cond: torch.Tensor):
        self.cond, self.shape, self.device = cond, tuple(cond.shape[-2:]), cond.device

    def windows(self, boxes, size, device):
        return torch.cat([self.cond[:, :, y : y + size, x : x + size] for y, x in boxes]).to(device)


def _shape(cs: torch.Tensor, conditioning: int) -> torch.Tensor:
    """Per-window channel 0, as in training: re-centred (1 m layouts) or unit range
    from raw coarse metres (cascade layouts)."""
    c = cs[:, 0]
    if conditioning >= 3:
        from .cascade import MIN_RANGE_M

        lo, hi = c.amin(dim=(1, 2), keepdim=True), c.amax(dim=(1, 2), keepdim=True)
        # A window whose coarse input was hidden (all zeros, as coarse dropout leaves it in
        # training) stays zero; normalising it would give -1, which training never shows.
        hidden = (cs[:, 0:4].abs().amax(dim=(1, 2, 3)) == 0).view(-1, 1, 1)
        cs[:, 0] = torch.where(hidden, c, (c - lo) / (hi - lo).clamp(min=MIN_RANGE_M) * 2 - 1)
    else:
        cs[:, 0] = c - c.mean(dim=(1, 2), keepdim=True)
    return cs


@torch.no_grad()
def denoise_field(model, x, sigma, cond, window, stride, batch, guidance=1.0, negative=None, direction=None,
                  plan=None):
    """One MultiDiffusion evaluation: average window predictions over the field.

    `cond` and `negative` provide conditioning windows (see TensorField); only a batch of
    windows is on the model's device at a time, so the field may stay in host memory.
    Guidance pushes away from `negative` or, without it, from the class-dropped condition.
    `direction` = (weight, channels): adds weight * [D(hidden) - D(hidden, no class)], the
    class effect the model learned with those (coarse) channels hidden. `plan`: from
    plan_windows; skipped windows predict 0 (the coarse input), guidance only in guided ones."""
    _, _, h, w = x.shape
    device = next(model.parameters()).device
    out = torch.zeros_like(x)
    size, boxes, skipped, guided = plan or plan_windows(h, w, window, stride)
    wt = _weights(size, x.device)
    # The window grid is regular and the weights separable, so their sum is an outer product.
    ramp = wt[0, 0, :, 0] / wt[0, 0, :, 0].max()
    rows, cols = torch.zeros(h, device=x.device), torch.zeros(w, device=x.device)
    for y in _starts(h, window, stride):
        rows[y : y + size] += ramp
    for xx in _starts(w, window, stride):
        cols[xx : xx + size] += ramp
    boxes = [b for b in boxes if b not in skipped]
    for i in range(0, len(boxes), batch):
        part = boxes[i : i + batch]
        xs = torch.cat([x[:, :, y : y + size, xx : xx + size] for y, xx in part]).to(device)
        raw = cond.windows(part, size, device)
        if direction is not None:
            hs = raw.clone()
            hs[:, list(direction[1])] = 0
            hs = _shape(hs, model.conditioning)
        cs = _shape(raw, model.conditioning)
        if negative is not None:
            ns = _shape(negative.windows(part, size, device), model.conditioning)
        sig = torch.full((len(part),), sigma, device=device)
        with torch.autocast(device.type, dtype=torch.bfloat16, enabled=device.type == "cuda"):
            d = model(xs, sig, cs).float()
            g = [j for j, b in enumerate(part) if guided is None or b in guided] if guidance != 1.0 else []
            if g:
                g = torch.tensor(g, device=device)
                if negative is not None:
                    uncond = ns[g]
                else:
                    uncond, k = cs[g], class_start(cs, model.num_classes)
                    uncond[:, k:] = 0
                    uncond[:, k] = 1
                du = model(xs[g], sig[g], uncond).float()
                d[g] = du + guidance * (d[g] - du)
            if direction is not None:
                hu, k = hs.clone(), class_start(hs, model.num_classes)
                hu[:, k:] = 0
                hu[:, k] = 1
                d = d + direction[0] * (model(xs, sig, hs).float() - model(xs, sig, hu).float())
        d = d.to(x.device)
        for j, (y, xx) in enumerate(part):
            out[:, :, y : y + size, xx : xx + size] += d[j : j + 1] * wt
    out /= rows[:, None]
    out /= cols[None, :]
    return out


@torch.no_grad()
def sample_field(model, cond, steps=32, window=256, stride=128, batch=8, seed=0, guidance=1.0, negative=None,
                 noise=None, hold=None, direction=None, skip=None, guide=None, plan=None):
    """Heun EDM sampling over a field of any size.

    cond: [1, C, H, W] tensor or a field with `shape`, `device` and `windows()`.
    noise: optional unit starting noise [1, T, H, W]; otherwise drawn from `seed`.
    hold: optional (known [1, T, H, W], weight [1, 1, H, W] in 0-1, sigma_cells), or a list of
    them: low-frequency guidance (ILVR, Choi et al. 2021). After every step the Gaussian
    low-pass of the sample is moved toward that of the known target, noised to the step's
    level, by the weight; detail finer than sigma_cells stays the model's own.
    direction: optional (weight, hidden channels), see denoise_field.
    skip: optional [H, W] bool, cells needing no detail: windows lying wholly in it are not
    evaluated and predict 0, so the result there is the coarse input, cross-faded by the
    window weights. guide: optional [H, W] bool, guidance only in windows touching it.
    plan: plan_windows of the same field, skip and guide, when the caller has it."""
    if isinstance(cond, torch.Tensor):
        cond = TensorField(cond)
    if isinstance(negative, torch.Tensor):
        negative = TensorField(negative)
    h, w = cond.shape
    plan = plan or plan_windows(h, w, window, stride, skip, guide)
    if len(plan[2]) == len(plan[1]):
        return torch.zeros((1, model.target_channels, h, w))
    sigmas = sigma_schedule(steps)
    if noise is None:
        gen = torch.Generator(device="cpu").manual_seed(seed)
        noise = torch.randn((1, model.target_channels, h, w), generator=gen)
    x = noise.to(cond.device) * sigmas[0]
    holds = [] if hold is None else [hold] if isinstance(hold, tuple) else list(hold)
    holds = [(k.to(cond.device), w.to(cond.device), s) for k, w, s in holds]
    hold_gen = torch.Generator(device="cpu").manual_seed(seed + 7919)
    # In-place updates keep at most four field-sized tensors alive.
    for i in range(steps):
        s, s_next = sigmas[i], sigmas[i + 1]
        d = denoise_field(model, x, s, cond, window, stride, batch, guidance, negative, direction, plan)
        d.sub_(x).div_(-s)  # d = (x - D) / s
        if s_next > 0:
            x_next = x + (s_next - s) * d
            d2 = denoise_field(model, x_next, s_next, cond, window, stride, batch, guidance, negative, direction,
                               plan)
            d2.sub_(x_next).div_(-s_next)
            del x_next
            d.add_(d2)
            del d2
            x.add_(d, alpha=(s_next - s) * 0.5)
        else:
            x.add_(d, alpha=s_next - s)
        del d
        for known, weight, hold_sigma in holds:
            eps = torch.randn(x.shape, generator=hold_gen).to(x.device)
            x.add_(weight * (_low_pass(known + s_next * eps, hold_sigma) - _low_pass(x, hold_sigma)))
    return x


def _low_pass(x: torch.Tensor, sigma: float) -> torch.Tensor:
    """Separable Gaussian blur of [N, C, H, W] with reflected edges."""
    r = max(1, int(3 * sigma))
    k = torch.exp(-torch.arange(-r, r + 1, dtype=x.dtype, device=x.device) ** 2 / (2 * sigma * sigma))
    k = (k / k.sum()).view(1, 1, 1, -1).repeat(x.shape[1], 1, 1, 1)
    y = F.conv2d(F.pad(x, (r, r, 0, 0), mode="reflect"), k, groups=x.shape[1])
    return F.conv2d(F.pad(y, (0, 0, r, r), mode="reflect"), k.transpose(2, 3), groups=x.shape[1])


def parameter_count(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters())
