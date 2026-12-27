#ifndef CAMERA_FAULT_INJECTOR_CONTENT_FAMILY_H
#define CAMERA_FAULT_INJECTOR_CONTENT_FAMILY_H

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <random>
#include <string>
#include <vector>

namespace camera_fault_injector
{





// Sliding-window box blur, horizontal. O(1) per pixel; border clamp.
inline void boxBlurH(const float *src, float *dst, const int width,
                     const int height, const int radius)
{
  const float norm = 1.0f / static_cast<float>(2 * radius + 1);
  for (int y = 0; y < height; ++y)
  {
    const float *s = src + static_cast<std::size_t>(y) * width;
    float *d = dst + static_cast<std::size_t>(y) * width;
    float acc = 0.0f;
    for (int i = -radius; i <= radius; ++i)
      acc += s[std::min(width - 1, std::max(0, i))];
    for (int x = 0; x < width; ++x)
    {
      d[x] = acc * norm;
      acc -= s[std::min(width - 1, std::max(0, x - radius))];
      acc += s[std::min(width - 1, std::max(0, x + radius + 1))];
    }
  }
}

// Sliding-window box blur, vertical.
inline void boxBlurV(const float *src, float *dst, const int width,
                     const int height, const int radius)
{
  const float norm = 1.0f / static_cast<float>(2 * radius + 1);
  for (int x = 0; x < width; ++x)
  {
    float acc = 0.0f;
    for (int i = -radius; i <= radius; ++i)
      acc += src[static_cast<std::size_t>(std::min(height - 1, std::max(0, i))) * width + x];
    for (int y = 0; y < height; ++y)
    {
      dst[static_cast<std::size_t>(y) * width + x] = acc * norm;
      acc -= src[static_cast<std::size_t>(std::min(height - 1, std::max(0, y - radius))) * width + x];
      acc += src[static_cast<std::size_t>(std::min(height - 1, std::max(0, y + radius + 1))) * width + x];
    }
  }
}

// Gaussian low-pass approximation: three box passes. This keeps the
// injector inside the 10 Hz budget at sigma up to 15 px while preserving
// the low-pass / information-depletion character of the perturbation.
// sigma in pixels (nominal; effective sigma ~= radius + 0.5).
inline void applyGaussianMono8(const std::uint8_t *src, const int width,
                               const int height, const std::size_t step,
                               const double sigma, std::uint8_t *dst)
{
  if (sigma <= 0.0)
  {
    for (int y = 0; y < height; ++y)
      std::memcpy(dst + static_cast<std::size_t>(y) * step,
                  src + static_cast<std::size_t>(y) * step,
                  static_cast<std::size_t>(width));
    return;
  }
  int radius = static_cast<int>(std::round(sigma));
  if (radius < 1) radius = 1;
  const std::size_t n = static_cast<std::size_t>(width) * height;
  std::vector<float> a(n);
  std::vector<float> b(n);
  for (int y = 0; y < height; ++y)
  {
    const std::uint8_t *s = src + static_cast<std::size_t>(y) * step;
    float *d = a.data() + static_cast<std::size_t>(y) * width;
    for (int x = 0; x < width; ++x) d[x] = static_cast<float>(s[x]);
  }
  for (int pass = 0; pass < 3; ++pass)
  {
    boxBlurH(a.data(), b.data(), width, height, radius);
    boxBlurV(b.data(), a.data(), width, height, radius);
  }
  for (int y = 0; y < height; ++y)
  {
    std::uint8_t *o = dst + static_cast<std::size_t>(y) * step;
    const float *s = a.data() + static_cast<std::size_t>(y) * width;
    for (int x = 0; x < width; ++x)
      o[x] = static_cast<std::uint8_t>(std::lround(std::min(255.0f, std::max(0.0f, s[x]))));
  }
}

// Whole-frame translation: dst(x,y) = src(x - dx, y), border replicated.
inline void applyTranslationMono8(const std::uint8_t *src, const int width,
                                  const int height, const std::size_t step,
                                  const int dx, std::uint8_t *dst)
{
  const std::size_t row_bytes = static_cast<std::size_t>(width);
  if (dx == 0)
  {
    for (int y = 0; y < height; ++y)
      std::memcpy(dst + static_cast<std::size_t>(y) * step,
                  src + static_cast<std::size_t>(y) * step, row_bytes);
    return;
  }
  for (int y = 0; y < height; ++y)
  {
    const std::uint8_t *s = src + static_cast<std::size_t>(y) * step;
    std::uint8_t *o = dst + static_cast<std::size_t>(y) * step;
    for (int x = 0; x < width; ++x)
    {
      int sx = x - dx;
      sx = std::min(width - 1, std::max(0, sx));
      o[x] = s[sx];
    }
  }
}

// Composite content anomaly at the acceptance boundary: whole-frame


// Benign sharpening: thresholded unsharp mask. out = src + amount*(src - G_sigma(src))
// where the correction is applied only where |src - G_sigma(src)| >= threshold.
// This is the frozen Stage 2 operator (amount=0.8, sigma=1.0, threshold=10):
// strong edges are boosted, flat/noisy areas are left untouched. mono8 only.
inline void applyBenignSharpenMono8(const std::uint8_t *src, const int width,
                                    const int height, const std::size_t step,
                                    const double amount, const double sigma,
                                    const int threshold, std::uint8_t *dst)
{
  if (amount <= 0.0 || sigma <= 0.0 || width <= 0 || height <= 0)
  {
    for (int y = 0; y < height; ++y)
      std::memcpy(dst + static_cast<std::size_t>(y) * step,
                  src + static_cast<std::size_t>(y) * step,
                  static_cast<std::size_t>(width));
    return;
  }
  int radius = static_cast<int>(std::ceil(3.0 * sigma));
  if (radius < 1) radius = 1;
  std::vector<float> kernel(static_cast<std::size_t>(2 * radius + 1));
  double ksum = 0.0;
  for (int k = -radius; k <= radius; ++k)
  {
    const double w = std::exp(-static_cast<double>(k * k) / (2.0 * sigma * sigma));
    kernel[static_cast<std::size_t>(k + radius)] = static_cast<float>(w);
    ksum += w;
  }
  for (float &w : kernel) w = static_cast<float>(w / ksum);

  const std::size_t n = static_cast<std::size_t>(width) * static_cast<std::size_t>(height);
  std::vector<float> horiz(n);
  std::vector<float> blur(n);

  for (int y = 0; y < height; ++y)
  {
    const std::uint8_t *row = src + static_cast<std::size_t>(y) * step;
    float *out = horiz.data() + static_cast<std::size_t>(y) * width;
    for (int x = 0; x < width; ++x)
    {
      double acc = 0.0;
      for (int k = -radius; k <= radius; ++k)
      {
        const int xx = std::min(width - 1, std::max(0, x + k));
        acc += static_cast<double>(kernel[static_cast<std::size_t>(k + radius)]) * row[xx];
      }
      out[x] = static_cast<float>(acc);
    }
  }

  for (int y = 0; y < height; ++y)
  {
    float *out = blur.data() + static_cast<std::size_t>(y) * width;
    for (int x = 0; x < width; ++x)
    {
      double acc = 0.0;
      for (int k = -radius; k <= radius; ++k)
      {
        const int yy = std::min(height - 1, std::max(0, y + k));
        acc += static_cast<double>(kernel[static_cast<std::size_t>(k + radius)]) *
               horiz[static_cast<std::size_t>(yy) * width + x];
      }
      out[x] = static_cast<float>(acc);
    }
  }

  for (int y = 0; y < height; ++y)
  {
    const std::uint8_t *row = src + static_cast<std::size_t>(y) * step;
    std::uint8_t *out = dst + static_cast<std::size_t>(y) * step;
    const float *b = blur.data() + static_cast<std::size_t>(y) * width;
    for (int x = 0; x < width; ++x)
    {
      const double diff = static_cast<double>(row[x]) - static_cast<double>(b[x]);
      double value = static_cast<double>(row[x]);
      if (std::abs(diff) >= static_cast<double>(threshold)) value += amount * diff;
      out[x] = static_cast<std::uint8_t>(std::lround(std::min(255.0, std::max(0.0, value))));
    }
  }
}

// Local lens-snow occluder: a soft haze disc, a cluster of bokeh flakes and
// 0.2% bright/dark speckle. radius_frac is relative to image height; the disc
// is centred at (0.30w, 0.42h) and its edge is smoothed over 0.40R. The flake
// mask is blurred with sigma 2.5 before compositing. mono8 only.
inline void applySnowBlobMono8(const std::uint8_t *src, const int width,
                               const int height, const std::size_t step,
                               const double radius_frac, const int flakes,
                               const double haze, const std::uint32_t seed,
                               std::uint8_t *dst)
{
  const std::size_t n = static_cast<std::size_t>(step) * static_cast<std::size_t>(height);
  std::memcpy(dst, src, n);
  if (radius_frac <= 0.0 || flakes <= 0 || width <= 0 || height <= 0) return;

  const int R = std::max(1, static_cast<int>(std::lround(radius_frac * height)));
  const int cx = static_cast<int>(0.30 * width);
  const int cy = static_cast<int>(0.42 * height);
  const double hz = std::min(1.0, std::max(0.0, haze));
  const double edge = 0.40 * R;

  for (int y = 0; y < height; ++y)
  {
    std::uint8_t *o = dst + static_cast<std::size_t>(y) * step;
    for (int x = 0; x < width; ++x)
    {
      const double dx = x - cx;
      const double dy = y - cy;
      const double r = std::sqrt(dx * dx + dy * dy);
      double a = (R - r) / edge;
      a = std::min(1.0, std::max(0.0, a));
      a = a * a * (3.0 - 2.0 * a) * hz;
      o[x] = static_cast<std::uint8_t>(std::lround(
          std::min(255.0, std::max(0.0, static_cast<double>(o[x]) * (1.0 - a) + 228.0 * a))));
    }
  }

  const std::size_t npix = static_cast<std::size_t>(width) * static_cast<std::size_t>(height);
  std::vector<std::uint8_t> mask(npix, 0);
  std::vector<std::uint8_t> blurred(npix, 0);
  std::mt19937 rng(seed);
  std::uniform_real_distribution<double> u01(0.0, 1.0);
  std::uniform_int_distribution<int> rad_dist(5, 22);
  std::uniform_int_distribution<int> val_dist(200, 255);
  const double pi = 3.14159265358979323846;
  for (int f = 0; f < flakes; ++f)
  {
    const double ang = u01(rng) * 2.0 * pi;
    const double rr = R * std::sqrt(u01(rng)) * 0.95;
    const int fx = cx + static_cast<int>(std::lround(rr * std::cos(ang)));
    const int fy = cy + static_cast<int>(std::lround(rr * std::sin(ang)));
    const int rad = rad_dist(rng);
    const int val = val_dist(rng);
    const int y0 = std::max(0, fy - rad);
    const int y1 = std::min(height - 1, fy + rad);
    const int x0 = std::max(0, fx - rad);
    const int x1 = std::min(width - 1, fx + rad);
    for (int y = y0; y <= y1; ++y)
      for (int x = x0; x <= x1; ++x)
        if ((x - fx) * (x - fx) + (y - fy) * (y - fy) <= rad * rad)
          mask[static_cast<std::size_t>(y) * width + x] = static_cast<std::uint8_t>(val);
  }
  applyGaussianMono8(mask.data(), width, height, width, 2.5, blurred.data());
  for (int y = 0; y < height; ++y)
  {
    std::uint8_t *o = dst + static_cast<std::size_t>(y) * step;
    for (int x = 0; x < width; ++x)
    {
      const double fa = static_cast<double>(blurred[static_cast<std::size_t>(y) * width + x]) / 255.0;
      o[x] = static_cast<std::uint8_t>(std::lround(
          std::min(255.0, std::max(0.0, static_cast<double>(o[x]) * (1.0 - fa) + 255.0 * fa * 0.92))));
    }
  }

  // 0.2% bright/dark speckle outside the main cluster (synthetic snow grains).
  const int nd = static_cast<int>(0.002 * static_cast<double>(width) * static_cast<double>(height));
  std::uniform_int_distribution<int> xd(0, width - 1);
  std::uniform_int_distribution<int> yd(0, height - 1);
  for (int i = 0; i < nd; ++i)
  {
    const int x = xd(rng);
    const int y = yd(rng);
    dst[static_cast<std::size_t>(y) * step + x] = (i % 2 == 0) ? 255 : 0;
  }
}


// Bilinear radial zoom around image center: scale = 1 + eps.
// eps > 0 expands image outward (mimics forward camera translation along optical axis).
// mono8/8UC1 only; border clamped.
inline void applyZoomMono8(const std::uint8_t *src, const int width,
                           const int height, const std::size_t step,
                           const double eps, std::uint8_t *dst)
{
  const double scale = 1.0 + eps;
  if (std::abs(eps) < 1e-9 || scale <= 0.1 || width <= 1 || height <= 1)
  {
    for (int y = 0; y < height; ++y)
      std::memcpy(dst + static_cast<std::size_t>(y) * step,
                  src + static_cast<std::size_t>(y) * step,
                  static_cast<std::size_t>(width));
    return;
  }
  const double cx = 0.5 * static_cast<double>(width - 1);
  const double cy = 0.5 * static_cast<double>(height - 1);
  const double inv_scale = 1.0 / scale;
  const int max_x = width - 1;
  const int max_y = height - 1;
  for (int y = 0; y < height; ++y)
  {
    const double sy = std::min(static_cast<double>(max_y),
                               std::max(0.0, cy + (static_cast<double>(y) - cy) * inv_scale));
    const int y0 = static_cast<int>(std::floor(sy));
    const int y1 = std::min(max_y, y0 + 1);
    const double wy = sy - static_cast<double>(y0);
    const std::uint8_t *row0 = src + static_cast<std::size_t>(y0) * step;
    const std::uint8_t *row1 = src + static_cast<std::size_t>(y1) * step;
    std::uint8_t *out = dst + static_cast<std::size_t>(y) * step;
    for (int x = 0; x < width; ++x)
    {
      const double sx = std::min(static_cast<double>(max_x),
                                 std::max(0.0, cx + (static_cast<double>(x) - cx) * inv_scale));
      const int x0 = static_cast<int>(std::floor(sx));
      const int x1 = std::min(max_x, x0 + 1);
      const double wx = sx - static_cast<double>(x0);
      const double v0 = (1.0 - wx) * static_cast<double>(row0[x0]) + wx * static_cast<double>(row0[x1]);
      const double v1 = (1.0 - wx) * static_cast<double>(row1[x0]) + wx * static_cast<double>(row1[x1]);
      const double v = (1.0 - wy) * v0 + wy * v1;
      out[x] = static_cast<std::uint8_t>(std::lround(std::min(255.0, std::max(0.0, v))));
    }
  }
}

// Bilinear subpixel translation: dst(x, y) = src(x - dx, y - dy), border clamped.
inline void applySubpixelTranslationMono8(const std::uint8_t *src, const int width,
                                          const int height, const std::size_t step,
                                          const double dx, const double dy,
                                          std::uint8_t *dst)
{
  if ((std::abs(dx) < 1e-9 && std::abs(dy) < 1e-9) || width <= 1 || height <= 1)
  {
    for (int y = 0; y < height; ++y)
      std::memcpy(dst + static_cast<std::size_t>(y) * step,
                  src + static_cast<std::size_t>(y) * step,
                  static_cast<std::size_t>(width));
    return;
  }
  const int max_x = width - 1;
  const int max_y = height - 1;
  for (int y = 0; y < height; ++y)
  {
    const double sy = std::min(static_cast<double>(max_y), std::max(0.0, static_cast<double>(y) - dy));
    const int y0 = static_cast<int>(std::floor(sy));
    const int y1 = std::min(max_y, y0 + 1);
    const double wy = sy - static_cast<double>(y0);
    const std::uint8_t *row0 = src + static_cast<std::size_t>(y0) * step;
    const std::uint8_t *row1 = src + static_cast<std::size_t>(y1) * step;
    std::uint8_t *out = dst + static_cast<std::size_t>(y) * step;
    for (int x = 0; x < width; ++x)
    {
      const double sx = std::min(static_cast<double>(max_x), std::max(0.0, static_cast<double>(x) - dx));
      const int x0 = static_cast<int>(std::floor(sx));
      const int x1 = std::min(max_x, x0 + 1);
      const double wx = sx - static_cast<double>(x0);
      const double v0 = (1.0 - wx) * static_cast<double>(row0[x0]) + wx * static_cast<double>(row0[x1]);
      const double v1 = (1.0 - wx) * static_cast<double>(row1[x0]) + wx * static_cast<double>(row1[x1]);
      const double v = (1.0 - wy) * v0 + wy * v1;
      out[x] = static_cast<std::uint8_t>(std::lround(std::min(255.0, std::max(0.0, v))));
    }
  }
}


// Rolling-shutter-like row-dependent horizontal shear: dx(y) = shear_px * ((y - cy) / cy).
inline void applyShearMono8(const std::uint8_t *src, const int width,
                            const int height, const std::size_t step,
                            const double shear_px, std::uint8_t *dst)
{
  if (std::abs(shear_px) < 1e-9 || width <= 1 || height <= 1)
  {
    for (int y = 0; y < height; ++y)
      std::memcpy(dst + static_cast<std::size_t>(y) * step,
                  src + static_cast<std::size_t>(y) * step,
                  static_cast<std::size_t>(width));
    return;
  }
  const double cy = 0.5 * static_cast<double>(height - 1);
  const int max_x = width - 1;
  for (int y = 0; y < height; ++y)
  {
    const double dx = shear_px * ((static_cast<double>(y) - cy) / cy);
    const std::uint8_t *row = src + static_cast<std::size_t>(y) * step;
    std::uint8_t *out = dst + static_cast<std::size_t>(y) * step;
    for (int x = 0; x < width; ++x)
    {
      const double sx = std::min(static_cast<double>(max_x), std::max(0.0, static_cast<double>(x) - dx));
      const int x0 = static_cast<int>(std::floor(sx));
      const int x1 = std::min(max_x, x0 + 1);
      const double wx = sx - static_cast<double>(x0);
      const double v = (1.0 - wx) * static_cast<double>(row[x0]) + wx * static_cast<double>(row[x1]);
      out[x] = static_cast<std::uint8_t>(std::lround(std::min(255.0, std::max(0.0, v))));
    }
  }
}

// Depth-gradient non-rigid lateral parallax warp: foreground (bottom/outer edges) shifts strongly,
// far center shifts weakly. Cannot be explained by pure yaw rotation.
inline void applyParallaxMono8(const std::uint8_t *src, const int width,
                               const int height, const std::size_t step,
                               const double parallax_px, std::uint8_t *dst)
{
  if (std::abs(parallax_px) < 1e-9 || width <= 1 || height <= 1)
  {
    for (int y = 0; y < height; ++y)
      std::memcpy(dst + static_cast<std::size_t>(y) * step,
                  src + static_cast<std::size_t>(y) * step,
                  static_cast<std::size_t>(width));
    return;
  }
  const double cx = 0.5 * static_cast<double>(width - 1);
  const double inv_h = 1.0 / static_cast<double>(height - 1);
  const int max_x = width - 1;
  for (int y = 0; y < height; ++y)
  {
    const double ny = static_cast<double>(y) * inv_h;
    const std::uint8_t *row = src + static_cast<std::size_t>(y) * step;
    std::uint8_t *out = dst + static_cast<std::size_t>(y) * step;
    for (int x = 0; x < width; ++x)
    {
      const double nx = std::abs(static_cast<double>(x) - cx) / cx;
      const double m = std::max(ny, nx);
      const double w = 0.25 + 0.75 * m * m;
      const double dx = parallax_px * w;
      const double sx = std::min(static_cast<double>(max_x), std::max(0.0, static_cast<double>(x) - dx));
      const int x0 = static_cast<int>(std::floor(sx));
      const int x1 = std::min(max_x, x0 + 1);
      const double wx = sx - static_cast<double>(x0);
      const double v = (1.0 - wx) * static_cast<double>(row[x0]) + wx * static_cast<double>(row[x1]);
      out[x] = static_cast<std::uint8_t>(std::lround(std::min(255.0, std::max(0.0, v))));
    }
  }
}

// Spatial non-uniform illumination gradient (outside global multiplicative tau model):
// dst(x, y) = clamp(src(x, y) + illum_amp * ((x - cx) / cx), 0, 255).
inline void applyIllumGradMono8(const std::uint8_t *src, const int width,
                                const int height, const std::size_t step,
                                const double illum_amp, std::uint8_t *dst)
{
  if (std::abs(illum_amp) < 1e-9 || width <= 1 || height <= 1)
  {
    for (int y = 0; y < height; ++y)
      std::memcpy(dst + static_cast<std::size_t>(y) * step,
                  src + static_cast<std::size_t>(y) * step,
                  static_cast<std::size_t>(width));
    return;
  }
  const double cx = 0.5 * static_cast<double>(width - 1);
  for (int y = 0; y < height; ++y)
  {
    const std::uint8_t *row = src + static_cast<std::size_t>(y) * step;
    std::uint8_t *out = dst + static_cast<std::size_t>(y) * step;
    for (int x = 0; x < width; ++x)
    {
      const double delta = illum_amp * ((static_cast<double>(x) - cx) / cx);
      const double v = static_cast<double>(row[x]) + delta;
      out[x] = static_cast<std::uint8_t>(std::lround(std::min(255.0, std::max(0.0, v))));
    }
  }
}

}  // namespace camera_fault_injector



#endif  // CAMERA_FAULT_INJECTOR_CONTENT_FAMILY_H
