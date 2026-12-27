// Offline unit test for the mono8 motion-blur kernel. No ROS, no estimator.
// Build: g++ -std=c++14 -O2 -Wall -Wextra -I. motion_blur_test.cpp -o motion_blur_test
#include "motion_blur.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <vector>

using camera_fault_injector::MotionBlurKind;
using camera_fault_injector::applyMotionBlurMono8;

namespace
{
int failures = 0;

void check(const bool ok, const char *what)
{
  std::printf("%s %s\n", ok ? "PASS" : "FAIL", what);
  if (!ok) ++failures;
}

struct BBox
{
  int min_x = 1 << 30;
  int min_y = 1 << 30;
  int max_x = -1;
  int max_y = -1;
  int count = 0;
  void add(int x, int y)
  {
    min_x = std::min(min_x, x);
    max_x = std::max(max_x, x);
    min_y = std::min(min_y, y);
    max_y = std::max(max_y, y);
    ++count;
  }
};

BBox brightBox(const std::vector<std::uint8_t> &img, int w, int h)
{
  BBox box;
  for (int y = 0; y < h; ++y)
    for (int x = 0; x < w; ++x)
      if (img[static_cast<std::size_t>(y) * w + x] > 0) box.add(x, y);
  return box;
}

void runCase(const MotionBlurKind kind, const char *name, int w, int h,
             const std::vector<std::uint8_t> &src, double dose)
{
  std::vector<std::uint8_t> dst(src.size(), 0);
  applyMotionBlurMono8(src.data(), w, h, static_cast<std::size_t>(w), kind, dose, 17, dst.data());
  const std::size_t cx = static_cast<std::size_t>(w / 2);
  const std::size_t cy = static_cast<std::size_t>(h / 2);

  if (dose == 0.0)
  {
    bool identical = true;
    for (std::size_t i = 0; i < src.size(); ++i)
      if (src[i] != dst[i]) identical = false;
    char label[128];
    std::snprintf(label, sizeof(label), "%s dose=0 identity", name);
    check(identical, label);
    return;
  }

  // The marker is a single white pixel at (cx+300, cy). The expected
  // displacement is d = theta * hypot((w-1)/2, (h-1)/2) ~= 7.85 px at 1 deg.
  const BBox box = brightBox(dst, w, h);
  const double d = (3.14159265358979323846 / 180.0) *
                   std::hypot(0.5 * (w - 1), 0.5 * (h - 1));
  char label[160];

  if (kind == MotionBlurKind::Linear)
  {
    const int width = box.max_x - box.min_x + 1;
    const int height = box.max_y - box.min_y + 1;
    std::snprintf(label, sizeof(label), "%s linear bbox w=%d h=%d (d=%.2f)", name, width, height, d);
    check(box.count > 0 && width >= 6 && width <= 12 && height == 1, label);
  }
  else if (kind == MotionBlurKind::Radial)
  {
    const int width = box.max_x - box.min_x + 1;
    const int height = box.max_y - box.min_y + 1;
    std::snprintf(label, sizeof(label), "%s radial bbox w=%d h=%d", name, width, height);
    check(box.count > 0 && width >= 3 && width <= 10 && height <= 2, label);
  }
  else
  {
    const int width = box.max_x - box.min_x + 1;
    const int height = box.max_y - box.min_y + 1;
    std::snprintf(label, sizeof(label), "%s rot bbox w=%d h=%d (arc~%.2f)", name, width, height, d);
    check(box.count > 0 && height >= 3 && height <= 8 && width <= 3, label);
  }

  // Center invariance for the two center-fixed kernels on a uniform field.
  std::vector<std::uint8_t> flat(src.size(), 128);
  std::vector<std::uint8_t> flat_out(src.size(), 0);
  applyMotionBlurMono8(flat.data(), w, h, static_cast<std::size_t>(w), kind, 1.0, 17,
                       flat_out.data());
  std::snprintf(label, sizeof(label), "%s uniform field preserved", name);
  check(flat_out[cy * static_cast<std::size_t>(w) + cx] == 128, label);
}
}  // namespace

int main()
{
  const int w = 720;
  const int h = 540;
  std::vector<std::uint8_t> gradient(static_cast<std::size_t>(w) * h, 0);
  for (int y = 0; y < h; ++y)
    for (int x = 0; x < w; ++x)
      gradient[static_cast<std::size_t>(y) * w + x] =
          static_cast<std::uint8_t>((x * 255 / (w - 1) + y * 255 / (h - 1)) / 2);

  // Single bright marker at radius ~300 px, on a black background.
  std::vector<std::uint8_t> marker(static_cast<std::size_t>(w) * h, 0);
  marker[static_cast<std::size_t>(270) * w + 660] = 255;

  runCase(MotionBlurKind::Rot, "marker", w, h, marker, 1.0);
  runCase(MotionBlurKind::Radial, "marker", w, h, marker, 1.0);
  runCase(MotionBlurKind::Linear, "marker", w, h, marker, 1.0);

  runCase(MotionBlurKind::Rot, "gradient", w, h, gradient, 0.0);
  runCase(MotionBlurKind::Radial, "gradient", w, h, gradient, 0.0);
  runCase(MotionBlurKind::Linear, "gradient", w, h, gradient, 0.0);

  // Single-frame cost at the real 720x540; the 10 Hz stream gives 100 ms.
  // N=17 is the quality reference; N=9 is the real-time candidate.
  std::vector<std::uint8_t> timing_out(gradient.size());
  for (const int n : {17, 9, 5})
  {
    const auto t0 = std::chrono::steady_clock::now();
    applyMotionBlurMono8(gradient.data(), w, h, static_cast<std::size_t>(w),
                         MotionBlurKind::Rot, 1.0, n, timing_out.data());
    const auto t1 = std::chrono::steady_clock::now();
    const double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
    std::printf("timing rot 720x540 N=%d: %.1f ms\n", n, ms);
    if (n == 17 && ms >= 100.0) ++failures;
  }

  std::printf(failures == 0 ? "ALL PASS\n" : "%d FAILURE(S)\n", failures);
  return failures == 0 ? 0 : 1;
}
