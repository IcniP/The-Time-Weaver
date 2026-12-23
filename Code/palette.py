"""World color palette remapping derived from the gothic graveyard reference image,
with slate-blue tones shifted into dusty gothic purple while preserving warm
parchment/gold highlights and crisp pixel-art alpha edges.
"""

import numpy as np
import pygame

# Gothic purple ramp derived from the reference image's 10-color palette
# (slate blues ~210° rotated to dusty twilight purple ~268° at matching luminance).
# Stops are (t, (R, G, B)) for smooth piecewise-linear interpolation in [0.0, 1.0].
PURPLE_GOTHIC_RAMP = (
    (0.00, (0, 0, 0)),         # #000000 pure black silhouette
    (0.10, (18, 12, 31)),      # #120c1f ultra-dark violet shadow (from #121e2f)
    (0.20, (30, 21, 50)),      # #1e1532 deep twilight plum (from #1a2a3f)
    (0.34, (47, 35, 72)),      # #2f2348 shadow gothic purple (from #293c54)
    (0.46, (62, 48, 90)),      # #3e305a mid-dark purple-slate (from #354a64)
    (0.58, (76, 61, 106)),     # #4c3d6a mid dusty purple (from #3e546c)
    (0.72, (95, 79, 126)),     # #5f4f7e twilight violet sky (from #4a657e)
    (0.86, (118, 102, 148)),   # #766694 misty lavender highlight (from #5c778f)
    (1.00, (148, 134, 172)),   # #9486ac pale misty lavender-slate
)

_RAMP_T = np.array([stop[0] for stop in PURPLE_GOTHIC_RAMP], dtype=np.float32)
_RAMP_RGB = np.array([stop[1] for stop in PURPLE_GOTHIC_RAMP], dtype=np.float32)

# Warm golden-parchment accent ramp (makes moon, lantern windows, gold trim, and light rays pop)
_WARM_DARK = np.array([224.0, 182.0, 96.0], dtype=np.float32)    # #e0b660 warm amber-gold
_WARM_MID = np.array([246.0, 218.0, 134.0], dtype=np.float32)    # #f6da86 luminous moon-gold
_WARM_LIGHT = np.array([255.0, 240.0, 168.0], dtype=np.float32)  # #fff0a8 glowing pale yellow

# Complementary muted warm taupe-ochre dirt ramp for outdoor platform rock/soil tiles
# Subtle yellowish-earth warmth that complements the purple world without overpowering it.
DIRT_OCHRE_RAMP = (
    (0.00, (64, 57, 50)),      # #403932 deep warm umber-slate dirt shadow
    (0.35, (82, 73, 61)),      # #52493d muted earthy ochre shadow
    (0.70, (102, 92, 74)),     # #665c4a soft dusty tan-yellow midtone
    (1.00, (122, 111, 88)),    # #7a6f58 subtle pale sandstone highlight
)
_DIRT_T = np.array([stop[0] for stop in DIRT_OCHRE_RAMP], dtype=np.float32)
_DIRT_RGB = np.array([stop[1] for stop in DIRT_OCHRE_RAMP], dtype=np.float32)

_SURFACE_CACHE = {}


def _eval_ramp(t, ramp_t=_RAMP_T, ramp_rgb=_RAMP_RGB):
    """Evaluate piecewise-linear RGB ramp for float array t in [0, 1]."""
    tc = np.clip(t, 0.0, 1.0)
    out = np.empty(tc.shape + (3,), dtype=np.float32)
    for c in range(3):
        out[..., c] = np.interp(tc, ramp_t, ramp_rgb[:, c])
    return out


def _rgb_to_hsv_np(rgb_f):
    """Vectorized RGB [0..1] -> (H [0..360), S [0..1], V [0..1])."""
    r = rgb_f[..., 0]
    g = rgb_f[..., 1]
    b = rgb_f[..., 2]
    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    delta = cmax - cmin

    h = np.zeros_like(cmax)
    mask = delta > 1e-6

    rm = mask & (cmax == r)
    gm = mask & (cmax == g) & ~rm
    bm = mask & ~rm & ~gm

    h[rm] = (60.0 * (((g[rm] - b[rm]) / delta[rm]) % 6.0))
    h[gm] = (60.0 * (((b[gm] - r[gm]) / delta[gm]) + 2.0))
    h[bm] = (60.0 * (((r[bm] - g[bm]) / delta[bm]) + 4.0))

    s = np.where(cmax > 1e-6, delta / np.maximum(cmax, 1e-6), 0.0)
    return h, s, cmax


def _hsv_to_rgb_np(h, s, v):
    """Vectorized HSV (H [0..360), S [0..1], V [0..1]) -> RGB [0..255]."""
    h = np.mod(h, 360.0)
    c = v * s
    x = c * (1.0 - np.abs(np.mod(h / 60.0, 2.0) - 1.0))
    m = v - c

    r = np.zeros_like(h)
    g = np.zeros_like(h)
    b = np.zeros_like(h)

    sector = (h / 60.0).astype(np.int32)
    m0 = sector == 0
    m1 = sector == 1
    m2 = sector == 2
    m3 = sector == 3
    m4 = sector == 4
    m5 = sector == 5

    r[m0], g[m0], b[m0] = c[m0], x[m0], 0.0
    r[m1], g[m1], b[m1] = x[m1], c[m1], 0.0
    r[m2], g[m2], b[m2] = 0.0, c[m2], x[m2]
    r[m3], g[m3], b[m3] = 0.0, x[m3], c[m3]
    r[m4], g[m4], b[m4] = x[m4], 0.0, c[m4]
    r[m5], g[m5], b[m5] = c[m5], 0.0, x[m5]

    out = np.stack([r + m, g + m, b + m], axis=-1)
    return np.clip(out * 255.0, 0.0, 255.0)


def recolor_world_surface(surface, role='world'):
    """Return a new pygame.Surface recolored to the purple gothic graveyard palette.

    Parameters
    ----------
    surface : pygame.Surface
        Source world surface (background layer or map tile).
    role : str
        'sky'   - Sky backdrop (0.png); preserves moon/glow and gives rich twilight violet range.
        'bg'    - Parallax layers (1.png..5.png); preserves warm window/ray glow & stained glass.
        'tile'  - Playable terrain/wall tiles; slightly lifted midtones for crisp platform readability.
        'spike' - Hazard spikes; keeps bright bone-silver contrast for gameplay clarity.
        'world' - Default alias for 'bg'.
    """
    if surface is None:
        return None

    surf = surface.convert_alpha()
    rgb = pygame.surfarray.array3d(surf).astype(np.float32)
    alpha = pygame.surfarray.array_alpha(surf)
    visible = alpha > 0
    if not np.any(visible):
        return surf

    rgb_f = rgb / 255.0
    h, s, v = _rgb_to_hsv_np(rgb_f)
    lum = 0.299 * rgb_f[..., 0] + 0.587 * rgb_f[..., 1] + 0.114 * rgb_f[..., 2]

    # Balanced intensity metric so saturated dark reds (G=0) map cleanly onto the purple ramp
    tone = 0.55 * lum + 0.45 * v

    if role == 'sky':
        # Lift sky onto dusty twilight purple -> misty lavender horizon so dark silhouettes pop
        mapped = _eval_ramp(np.clip(tone * 0.95 + 0.34, 0.36, 0.92))
    elif role == 'tile':
        # Keep cracks dark while lifting rock/stone midtones for crisp platform readability
        lifted = np.where(tone < 0.14, tone * 0.75, np.clip(tone * 1.42 + 0.05, 0.0, 0.96))
        mapped = _eval_ramp(lifted)
    elif role == 'spike':
        # Keep spikes high-contrast pale bone/silver with deep violet-black outline
        out = rgb.copy()
        dark_mask = visible & (lum < 0.25)
        light_mask = visible & (lum >= 0.25)
        out[dark_mask] = (14, 9, 24)
        out[light_mask] = (212, 204, 218)
        return _build_surface(out, alpha)
    else:  # 'bg' / 'world'
        mapped = _eval_ramp(np.clip(tone * 1.12, 0.0, 0.94))

    out = mapped
    out_alpha = alpha.copy()

    # 1. Yellowish dusty-ochre dirt/rock body for outdoor platform tiles
    #    (keeps deep purple grass cap and dark violet cracks intact)
    if role == 'tile':
        dirt_mask = (
            visible
            & ((rgb[..., 0] - rgb[..., 2]) >= 32.0)
            & (rgb[..., 1] >= 24.0)
            & (rgb[..., 0] <= 165.0)
        )
        if np.any(dirt_mask):
            # Map original dirt luminance (~0.18..0.37) cleanly across the ochre ramp
            dt = np.clip((lum[dirt_mask] - 0.18) / 0.20, 0.0, 1.0)
            out[dirt_mask] = _eval_ramp(dt, _DIRT_T, _DIRT_RGB)

    # 2. Pop warm yellow highlights: moon, glowing castle windows, gold trim, candlesticks, stained-glass gold, & light rays
    warm_highlight = visible & (h >= 22.0) & (h <= 72.0) & (v >= 0.62) & (lum >= 0.48)
    if np.any(warm_highlight):
        wt = np.clip((lum[warm_highlight] - 0.48) / 0.52, 0.0, 1.0)
        warm_rgb = np.empty((wt.shape[0], 3), dtype=np.float32)
        for c in range(3):
            warm_rgb[:, c] = np.interp(wt, [0.0, 0.62, 1.0], [_WARM_DARK[c], _WARM_MID[c], _WARM_LIGHT[c]])
        # Blend strongly toward luminous warm gold so lights, moon, and rays really pop
        out[warm_highlight] = rgb[warm_highlight] * 0.20 + warm_rgb * 0.80

        # Boost semi-transparent light rays / glow overlays (e.g. forest/3.png, castle/5.png) so beams shimmer clearly
        if role == 'bg':
            ray_mask = warm_highlight & (alpha > 10) & (alpha < 120)
            if np.any(ray_mask):
                out[ray_mask] = np.array([255.0, 228.0, 132.0], dtype=np.float32)
                out_alpha[ray_mask] = np.clip(alpha[ray_mask].astype(np.float32) * 1.55, 0, 125).astype(np.uint8)

    # 3. Preserve cool pale gems/highlights in castle tiles & stained glass, shifting blue -> lavender
    cool_gem = visible & (h >= 185.0) & (h <= 255.0) & (v >= 0.62) & (s <= 0.45)
    if np.any(cool_gem):
        gem_h = np.full(np.count_nonzero(cool_gem), 266.0, dtype=np.float32)
        gem_s = np.clip(s[cool_gem] * 0.65, 0.08, 0.28)
        gem_v = np.clip(v[cool_gem] * 0.90, 0.55, 0.90)
        out[cool_gem] = _hsv_to_rgb_np(gem_h, gem_s, gem_v)

    # 4. Harmonize colorful stained-glass windows (saturated blues/cyans/teals/purples in castle/1 & 4)
    stained_glass = visible & (role == 'bg') & (s >= 0.35) & (v >= 0.38) & (h >= 140.0) & (h <= 315.0)
    if np.any(stained_glass):
        sg_h = np.where(h[stained_glass] < 250.0, h[stained_glass] + 42.0, h[stained_glass])
        sg_s = np.clip(s[stained_glass] * 0.72, 0.20, 0.62)
        sg_v = np.clip(v[stained_glass] * 0.85, 0.32, 0.82)
        out[stained_glass] = _hsv_to_rgb_np(sg_h, sg_s, sg_v)

    # 5. Castle red carpet trim -> rich royal gothic purple (distinct from dark stone bricks)
    if role in ('tile', 'bg'):
        carpet_red = visible & ((h <= 20.0) | (h >= 342.0)) & (s >= 0.60) & (v >= 0.55)
        if np.any(carpet_red):
            cp_h = np.full(np.count_nonzero(carpet_red), 274.0, dtype=np.float32)
            cp_s = np.clip(s[carpet_red] * 0.52, 0.28, 0.46)
            cp_v = np.clip(v[carpet_red] * 0.62, 0.36, 0.58)
            out[carpet_red] = _hsv_to_rgb_np(cp_h, cp_s, cp_v)

    return _build_surface(out, out_alpha)


def _build_surface(rgb_float, alpha_arr):
    """Assemble an alpha-preserving pygame.Surface from float RGB and uint8 alpha arrays."""
    w, h = alpha_arr.shape
    result = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.surfarray.blit_array(result, np.clip(rgb_float, 0, 255).astype(np.uint8))
    dst_alpha = pygame.surfarray.pixels_alpha(result)
    dst_alpha[...] = alpha_arr
    del dst_alpha
    return result.convert_alpha()


def get_recolored_world_image(path, role='bg'):
    """Load and cache a recolored world image from disk."""
    key = (path, role)
    surf = _SURFACE_CACHE.get(key)
    if surf is None:
        raw = pygame.image.load(path).convert_alpha()
        surf = recolor_world_surface(raw, role=role)
        _SURFACE_CACHE[key] = surf
    return surf


def get_recolored_tile(tile_surf, cache_key, role='tile'):
    """Cache-recolor a TMX tile surface."""
    key = ('tile', cache_key, role)
    surf = _SURFACE_CACHE.get(key)
    if surf is None:
        surf = recolor_world_surface(tile_surf, role=role)
        _SURFACE_CACHE[key] = surf
    return surf
