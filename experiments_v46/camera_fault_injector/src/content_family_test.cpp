#include "content_family.h"

#include <cassert>
#include <chrono>
#include <cstdio>
#include <vector>

using namespace camera_fault_injector;

namespace
{



void testGaussian()
{
  const int w = 64;
  const int h = 48;
  const std::size_t step = static_cast<std::size_t>(w);
  std::vector<std::uint8_t> img(static_cast<std::size_t>(w) * h, 0);
  img[static_cast<std::size_t>(16) * w + 16] = 255;
  std::vector<std::uint8_t> out(img.size());
  applyGaussianMono8(img.data(), w, h, step, 2.0, out.data());
  long total = 0;
  for (std::uint8_t v : out) total += v;
  std::printf("gauss impulse center=%d total=%ld\n", static_cast<int>(out[16 * w + 16]), total);
  assert(out[16 * w + 16] < 255);
  assert(total > 200 && total < 320);

  std::vector<std::uint8_t> flat(static_cast<std::size_t>(w) * h, 100);
  applyGaussianMono8(flat.data(), w, h, step, 3.0, out.data());
  assert(out[0] >= 99 && out[0] <= 101);
  assert(out[static_cast<std::size_t>(h - 1) * w] >= 99 &&
         out[static_cast<std::size_t>(h - 1) * w] <= 101);

  std::vector<std::uint8_t> id(img.size(), 0);
  applyGaussianMono8(img.data(), w, h, step, 0.0, id.data());
  assert(id == img);
}

void testTranslation()
{
  const int w = 64;
  const int h = 48;
  const std::size_t step = static_cast<std::size_t>(w);
  std::vector<std::uint8_t> img(static_cast<std::size_t>(w) * h, 100);
  img[static_cast<std::size_t>(20) * w + 10] = 200;
  std::vector<std::uint8_t> out(img.size());
  applyTranslationMono8(img.data(), w, h, step, 5, out.data());
  assert(out[static_cast<std::size_t>(20) * w + 15] == 200);
  assert(out[static_cast<std::size_t>(20) * w + 5] == 100);
  assert(out[static_cast<std::size_t>(20) * w + 0] == 100);  // replicated border
  std::vector<std::uint8_t> id(img.size(), 0);
  applyTranslationMono8(img.data(), w, h, step, 0, id.data());
  assert(id == img);
}



void testSnowBlob()
{
  const int w = 720;
  const int h = 540;
  const std::size_t step = static_cast<std::size_t>(w);
  std::vector<std::uint8_t> img(static_cast<std::size_t>(w) * h, 100);
  std::vector<std::uint8_t> out(img.size());

  applySnowBlobMono8(img.data(), w, h, step, 0.22, 30, 0.30, 20261127, out.data());
  const int center = out[static_cast<std::size_t>(static_cast<int>(0.42 * h)) * w +
                         static_cast<int>(0.30 * w)];
  const int corner = out[0];
  std::printf("snow_blob center=%d corner=%d\n", center, corner);
  assert(center > 120);
  assert(corner >= 100 && corner <= 120);

  std::vector<std::uint8_t> out2(img.size());
  applySnowBlobMono8(img.data(), w, h, step, 0.22, 30, 0.30, 20261127, out2.data());
  assert(out == out2);

  long areas[3] = {0, 0, 0};
  const double radii[3] = {0.14, 0.22, 0.30};
  const int flakes[3] = {18, 30, 45};
  for (int k = 0; k < 3; ++k)
  {
    applySnowBlobMono8(img.data(), w, h, step, radii[k], flakes[k], 0.30, 20261127, out.data());
    for (std::size_t i = 0; i < out.size(); ++i)
      if (out[i] != img[i]) ++areas[k];
    std::printf("snow_blob radius=%.2f modified=%ld (%.2f%%)\n", radii[k], areas[k],
                100.0 * static_cast<double>(areas[k]) / static_cast<double>(out.size()));
  }
  assert(areas[0] < areas[1] && areas[1] < areas[2]);

  const auto t0 = std::chrono::steady_clock::now();
  applySnowBlobMono8(img.data(), w, h, step, 0.22, 30, 0.30, 20261127, out.data());
  const auto t1 = std::chrono::steady_clock::now();
  const double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
  std::printf("snow_blob timing 720x540: %.1f ms\n", ms);
  assert(ms < 100.0);
}

void testTiming()
{
  const int w = 720;
  const int h = 540;
  const std::size_t step = static_cast<std::size_t>(w);
  std::vector<std::uint8_t> img(static_cast<std::size_t>(w) * h, 100);
  std::vector<std::uint8_t> out(img.size());

  auto t1 = std::chrono::steady_clock::now();
  applyGaussianMono8(img.data(), w, h, step, 10.0, out.data());
  auto t2 = std::chrono::steady_clock::now();
  applyTranslationMono8(img.data(), w, h, step, 20, out.data());
  auto t3 = std::chrono::steady_clock::now();

  const double gauss_ms = std::chrono::duration<double, std::milli>(t2 - t1).count();
  const double trans_ms = std::chrono::duration<double, std::milli>(t3 - t2).count();
  std::printf("timing 720x540: gauss(s=10)=%.1f ms trans=%.1f ms\n", gauss_ms, trans_ms);
  assert(gauss_ms < 100.0);
  assert(trans_ms < 100.0);
}

}  // namespace

int main()
{
  testGaussian();
  testTranslation();
  testSnowBlob();
  testTiming();
  std::printf("ALL PASS\n");
  return 0;
}
