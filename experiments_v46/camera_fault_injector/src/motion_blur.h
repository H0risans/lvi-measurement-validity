#ifndef CAMERA_FAULT_INJECTOR_MOTION_BLUR_H
#define CAMERA_FAULT_INJECTOR_MOTION_BLUR_H

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <vector>

namespace camera_fault_injector
{

enum class MotionBlurKind
{
  Rot,
  Radial,
  Linear
};

inline double motionBlurClamp(const double v, const double lo, const double hi)
{
  return v < lo ? lo : (v > hi ? hi : v);
}

// Bilinear sample, edge-clamped. Used by rot/radial (source y varies).
inline double motionBlurSampleBilinear(const std::uint8_t *src, const int width,
                                       const int height, const std::size_t step,
                                       const double x_in, const double y_in)
{
  const double x = motionBlurClamp(x_in, 0.0, static_cast<double>(width - 1));
  const double y = motionBlurClamp(y_in, 0.0, static_cast<double>(height - 1));
  const int x0 = static_cast<int>(std::floor(x));
  const int y0 = static_cast<int>(std::floor(y));
  const int x1 = std::min(x0 + 1, width - 1);
  const int y1 = std::min(y0 + 1, height - 1);
  const double fx = x - static_cast<double>(x0);
  const double fy = y - static_cast<double>(y0);
  const double v00 = static_cast<double>(src[static_cast<std::size_t>(y0) * step + x0]);
  const double v10 = static_cast<double>(src[static_cast<std::size_t>(y0) * step + x1]);
  const double v01 = static_cast<double>(src[static_cast<std::size_t>(y1) * step + x0]);
  const double v11 = static_cast<double>(src[static_cast<std::size_t>(y1) * step + x1]);
  const double top = v00 + fx * (v10 - v00);
  const double bottom = v01 + fx * (v11 - v01);
  return top + fy * (bottom - top);
}

// Horizontal-only bilinear sample; linear blur keeps sy = y exactly, so the
// y interpolation and the y clamp are not needed.
inline double motionBlurSampleLinear(const std::uint8_t *row, const int width,
                                     const double x_in)
{
  const double x = motionBlurClamp(x_in, 0.0, static_cast<double>(width - 1));
  const int x0 = static_cast<int>(std::floor(x));
  const int x1 = std::min(x0 + 1, width - 1);
  const double fx = x - static_cast<double>(x0);
  const double v0 = static_cast<double>(row[x0]);
  const double v1 = static_cast<double>(row[x1]);
  return v0 + fx * (v1 - v0);
}

// 单通道 8-bit 图像的运动模糊。dose_deg 是曝光期内的角位移（度）：
//   rot    : 绕光轴旋转 [-dose/2, +dose/2]
//   radial : 以图像中心为不动点缩放 [1-dose/2, 1+dose/2]
//   linear : 沿 +x 平移 [-d/2, +d/2]，d = dose_rad * r_corner
// 三者都用「角点位移」匹配：d = theta * hypot((w-1)/2, (h-1)/2)。
// src/dst 可以是同一块内存：函数先整体 memmove，再只写有效像素。
inline void applyMotionBlurMono8(const std::uint8_t *src, const int width,
                                 const int height, const std::size_t step,
                                 const MotionBlurKind kind, const double dose_deg,
                                 const int samples_in, std::uint8_t *dst)
{
  const std::size_t bytes = step * static_cast<std::size_t>(height);
  std::memmove(dst, src, bytes);
  if (width <= 1 || height <= 1 || bytes == 0) return;

  const double theta = std::max(0.0, dose_deg) * 3.14159265358979323846 / 180.0;
  const int samples = std::max(2, samples_in);
  const double cx = 0.5 * static_cast<double>(width - 1);
  const double cy = 0.5 * static_cast<double>(height - 1);
  const double r_corner = std::hypot(cx, cy);
  const double d = theta * r_corner;

  // Per-sample geometry is identical for every pixel: hoist the trig out of
  // the pixel loop. With N=17 this is the difference between ~220 ms and a
  // real-time frame at 10 Hz.
  std::vector<double> ca(samples), sa(samples), scale(samples), shift(samples);
  for (int k = 0; k < samples; ++k)
  {
    const double a = static_cast<double>(k) / static_cast<double>(samples - 1) - 0.5;
    ca[k] = std::cos(a * theta);
    sa[k] = std::sin(a * theta);
    scale[k] = 1.0 + a * theta;
    shift[k] = a * d;
  }

  if (kind == MotionBlurKind::Linear)
  {
    for (int y = 0; y < height; ++y)
    {
      const std::uint8_t *row = src + static_cast<std::size_t>(y) * step;
      std::uint8_t *out_row = dst + static_cast<std::size_t>(y) * step;
      for (int x = 0; x < width; ++x)
      {
        double sum = 0.0;
        for (int k = 0; k < samples; ++k)
          sum += motionBlurSampleLinear(row, width, static_cast<double>(x) - shift[k]);
        const long rounded = std::lround(sum / static_cast<double>(samples));
        out_row[x] = static_cast<std::uint8_t>(std::min(255L, std::max(0L, rounded)));
      }
    }
    return;
  }

  for (int y = 0; y < height; ++y)
  {
    const double dy = static_cast<double>(y) - cy;
    std::uint8_t *out_row = dst + static_cast<std::size_t>(y) * step;
    for (int x = 0; x < width; ++x)
    {
      const double dx = static_cast<double>(x) - cx;
      double sum = 0.0;
      for (int k = 0; k < samples; ++k)
      {
        double sx, sy;
        if (kind == MotionBlurKind::Rot)
        {
          sx = cx + ca[k] * dx - sa[k] * dy;
          sy = cy + sa[k] * dx + ca[k] * dy;
        }
        else
        {
          sx = cx + scale[k] * dx;
          sy = cy + scale[k] * dy;
        }
        sum += motionBlurSampleBilinear(src, width, height, step, sx, sy);
      }
      const long rounded = std::lround(sum / static_cast<double>(samples));
      out_row[x] = static_cast<std::uint8_t>(std::min(255L, std::max(0L, rounded)));
    }
  }
}

}  // namespace camera_fault_injector

#endif  // CAMERA_FAULT_INJECTOR_MOTION_BLUR_H
