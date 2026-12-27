#include <ros/ros.h>
#include <sensor_msgs/Image.h>

#include "motion_blur.h"
#include "content_family.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <deque>
#include <fstream>
#include <iomanip>
#include <limits>
#include <memory>
#include <queue>
#include <random>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace camera_fault_injector
{

enum class Mode
{
  Passthrough,
  TimestampFixed,
  TimestampStep,
  TimestampDrift,
  DeliveryDelay,
  DeliveryBurst,
  DropRandom,
  DropBurst,
  ContentFreeze,
  ContentLag,
  ContentLagTime,
  ContentReplay,
  GainGlobal,
  SaturateRegion,
  MotionBlurRot,
  MotionBlurRadial,
  MotionBlurLinear,
  GaussianBlur,
  Translation,
  BenignSharpen,
  SnowBlob,
  ZoomRamp,
  TransRamp,
  ShearOsc,
  ParallaxOsc,
  IllumGradOsc
};

Mode parseMode(const std::string &value)
{
  if (value == "passthrough" || value == "none") return Mode::Passthrough;
  if (value == "timestamp_fixed") return Mode::TimestampFixed;
  if (value == "timestamp_step") return Mode::TimestampStep;
  if (value == "timestamp_drift") return Mode::TimestampDrift;
  if (value == "delivery_delay") return Mode::DeliveryDelay;
  if (value == "delivery_burst") return Mode::DeliveryBurst;
  if (value == "drop_random") return Mode::DropRandom;
  if (value == "drop_burst") return Mode::DropBurst;
  if (value == "content_freeze") return Mode::ContentFreeze;
  if (value == "content_lag") return Mode::ContentLag;
  if (value == "content_lag_time") return Mode::ContentLagTime;
  if (value == "content_replay") return Mode::ContentReplay;
  if (value == "gain_global") return Mode::GainGlobal;
  if (value == "saturate_region") return Mode::SaturateRegion;
  if (value == "motion_blur_rot") return Mode::MotionBlurRot;
  if (value == "motion_blur_radial") return Mode::MotionBlurRadial;
  if (value == "motion_blur_linear") return Mode::MotionBlurLinear;
  if (value == "gaussian_blur") return Mode::GaussianBlur;
  if (value == "translation") return Mode::Translation;
  if (value == "benign_sharpen") return Mode::BenignSharpen;
  if (value == "snow_blob") return Mode::SnowBlob;
  if (value == "zoom_ramp") return Mode::ZoomRamp;
  if (value == "trans_ramp") return Mode::TransRamp;
  if (value == "shear_osc2s") return Mode::ShearOsc;
  if (value == "parallax_osc2s") return Mode::ParallaxOsc;
  if (value == "illum_osc2s") return Mode::IllumGradOsc;
  throw std::invalid_argument("unsupported mode: " + value);
}

bool isDeliveryMode(const Mode mode)
{
  return mode == Mode::DeliveryDelay || mode == Mode::DeliveryBurst;
}

bool isContentMode(const Mode mode)
{
  return mode == Mode::ContentFreeze || mode == Mode::ContentLag ||
         mode == Mode::ContentLagTime || mode == Mode::ContentReplay;
}

bool isPhotometricMode(const Mode mode)
{
  return mode == Mode::GainGlobal || mode == Mode::SaturateRegion;
}

bool isGeometricMode(const Mode mode)
{
  return mode == Mode::MotionBlurRot || mode == Mode::MotionBlurRadial ||
         mode == Mode::MotionBlurLinear;
}

bool isContentFamilyMode(const Mode mode)
{
  return mode == Mode::GaussianBlur || mode == Mode::Translation ||
         mode == Mode::SnowBlob || mode == Mode::BenignSharpen ||
         mode == Mode::ZoomRamp || mode == Mode::TransRamp ||
         mode == Mode::ShearOsc || mode == Mode::ParallaxOsc || mode == Mode::IllumGradOsc;
}

// 时间比较一律走整数纳秒：sec*1e9 + nsec。用浮点秒做 "s <= t − L" 时，
// 标称滞后恰好等于采样间隔整数倍的情形会把"相等"判到哪一侧取决于
// double 的舍入，边界不可复现，且四位小数打印会掩盖差别（V07 / D-12）。
// 纪元约 1.65e9 s，乘 1e9 约 1.65e18，远在 int64 范围内。
std::int64_t stampToNsec(const ros::Time &stamp)
{
  return static_cast<std::int64_t>(stamp.sec) * 1000000000LL +
         static_cast<std::int64_t>(stamp.nsec);
}

std::int64_t secondsToNsec(const double seconds)
{
  return static_cast<std::int64_t>(std::llround(seconds * 1e9));
}

struct BufferedImage
{
  std::uint64_t receive_seq = 0;
  double original_stamp_s = 0.0;
  // 整数时间域（laggedSourceByTime 用）。与上面的 double 并存，是为了让
  // 既有的 double 路径逐位不变 —— 旧协议回归要求如此。
  std::int64_t stamp_ns = 0;
  sensor_msgs::ImageConstPtr message;
};

// 冻结事件表的附加列（v2.1 决定二）。历史按帧路径不填这些字段，保持旧列逐位不变；
// 新列在旧行上写空/NaN，是"这一行不是按时间规则产生的"，不是"取到第 0 帧"。
struct ContentLogMeta
{
  std::int64_t target_ns = -1;         // 目标图像原始采集时间（整数纳秒）
  std::int64_t source_ns = -1;         // 实际取用的源帧原始采集时间（整数纳秒）
  std::int64_t requested_lag_ns = -1;  // 配置滞后 L
  std::int64_t actual_age_ns = -1;     // t − s
  std::int64_t lag_excess_ns = -1;     // (t − s) − L，按构造恒 >= 0
  const char *lag_rule = "";           // 空 = 非按时间取源
  const char *source_pool = "";        // 空 = 未声明源池
  bool semantic_gap = false;           // 无合格源，已按缺口显式记录
};

struct ScheduledImage
{
  double due_time_s = 0.0;
  std::uint64_t order = 0;
  sensor_msgs::ImageConstPtr message;
};

struct ScheduledLater
{
  bool operator()(const ScheduledImage &lhs, const ScheduledImage &rhs) const
  {
    if (lhs.due_time_s != rhs.due_time_s) return lhs.due_time_s > rhs.due_time_s;
    return lhs.order > rhs.order;
  }
};

class CameraFaultInjector
{
public:
  CameraFaultInjector()
    : nh_(),
      pnh_("~"),
      rng_(1),
      uniform_(0.0, 1.0)
  {
    loadParameters();
    validateParameters();
    openFaultLog();

    publisher_ = nh_.advertise<sensor_msgs::Image>(output_topic_, publisher_queue_size_);
    subscriber_ = nh_.subscribe(input_topic_, subscriber_queue_size_,
                                &CameraFaultInjector::imageCallback, this);

    if (isDeliveryMode(mode_))
    {
      const double timer_period_s = timer_period_ms_ / 1000.0;
      if (delay_clock_ == "wall")
      {
        wall_timer_ = nh_.createWallTimer(ros::WallDuration(timer_period_s),
                                          &CameraFaultInjector::wallTimerCallback, this);
      }
      else
      {
        ros_timer_ = nh_.createTimer(ros::Duration(timer_period_s),
                                     &CameraFaultInjector::rosTimerCallback, this);
      }
    }

    ROS_INFO_STREAM("camera_fault_injector ready: mode=" << mode_name_
                    << " input=" << nh_.resolveName(input_topic_)
                    << " output=" << nh_.resolveName(output_topic_)
                    << " window=[" << start_time_s_ << ", " << end_time_s_ << ") s"
                    << " magnitude=" << magnitude_ms_ << " ms"
                    << " seed=" << seed_
                    << " select=" << select_stride_ << "@" << select_phase_
                    << " blur_dose_deg=" << blur_dose_deg_
                    << " blur_samples=" << blur_samples_
                    << " gaussian_sigma=" << gaussian_sigma_
                    << " translation_dx=" << translation_dx_
                    << " snow_blob_radius=" << snow_blob_radius_
                    << " snow_blob_flakes=" << snow_blob_flakes_
                    << " snow_blob_haze=" << snow_blob_haze_
                    << " zoom_max=" << zoom_max_
                    << " zoom_profile=" << zoom_profile_
                    << " trans_ramp_dx=" << trans_ramp_dx_);
  }

  ~CameraFaultInjector()
  {
    if (fault_log_.is_open())
    {
      // 运行摘要必须落在随数据一起留存的文件里。退出路径上 rosconsole 已经
      // 关闭（ros::shutdown() 之后 ROS_INFO 不再输出，P3 与本次验收的
      // injector.log 里都没有 summary 行），所以只打日志等于没有记录。
      // 写成 '#' 注释行：所有既有读取方都跳过 '#'，原有数据行的列不变。
      fault_log_ << "# summary received=" << received_count_
                 << " published=" << published_count_
                 << " modified_stamp=" << modified_stamp_count_
                 << " modified_content=" << modified_content_count_
                 << " delayed=" << delayed_count_
                 << " dropped=" << dropped_count_
                 << " select_skipped=" << select_skipped_count_
                 << " pending=" << pending_.size()
                 // 语义缺口计数：非零表示这次运行的故障窗没有按配置的滞后注满。
                 << " content_lag_time_gap=" << content_lag_time_gap_count_
                 << " fault_log_rows=" << fault_log_rows_ << "\n";
      fault_log_.flush();
      fault_log_.close();
    }
    ROS_INFO_STREAM("camera_fault_injector summary: received=" << received_count_
                    << " published=" << published_count_
                    << " modified_stamp=" << modified_stamp_count_
                    << " modified_content=" << modified_content_count_
                    << " delayed=" << delayed_count_
                    << " dropped=" << dropped_count_
                    << " select_skipped=" << select_skipped_count_
                    << " pending=" << pending_.size()
                    // 语义缺口计数必须出现在运行摘要里：若它非零，这次运行的故障窗
                    // 并没有按配置的滞后注满，事件表的行动列也各自可查。
                    << " content_lag_time_gap=" << content_lag_time_gap_count_
                    << " fault_log_rows=" << fault_log_rows_);
  }

private:
  void loadParameters()
  {
    pnh_.param<std::string>("mode", mode_name_, "passthrough");
    pnh_.param<std::string>("input_topic", input_topic_, "/alphasense/cam0/image_raw");
    pnh_.param<std::string>("output_topic", output_topic_, "/fault_injector/image_raw");
    // NEW-PROTOCOL: fixed-phase input selection (see frozen input protocol, P0).
    // select_stride=1 disables selection and keeps the legacy 1:1 passthrough.
    pnh_.param<int>("select_stride", select_stride_, 1);
    pnh_.param<int>("select_phase", select_phase_, 0);
    pnh_.param<double>("start_time_s", start_time_s_, 0.0);
    pnh_.param<double>("end_time_s", end_time_s_, -1.0);
    pnh_.param<double>("magnitude_ms", magnitude_ms_, 0.0);
    pnh_.param<int>("burst_length_frames", burst_length_frames_, 0);
    pnh_.param<double>("drop_probability", drop_probability_, 0.0);
    pnh_.param<int>("history_lag_frames", history_lag_frames_, 1);
    // v2.1 决定二：正式 P2 用「按时间取源」而非「按帧回退」。独立模式与独立参数，
    // 使 content_lag 的历史行为逐位不变（旧结果不得贴上新版本标签）。
    pnh_.param<double>("content_lag_s", content_lag_s_, -1.0);
    pnh_.param<double>("lag_time_margin_s", lag_time_margin_s_, 1.0);
    pnh_.param<double>("replay_interval_s", replay_interval_s_, 1.0);
    pnh_.param<int>("seed", seed_, 20260819);
    pnh_.param<bool>("drift_hold_after_end", drift_hold_after_end_, true);
    pnh_.param<bool>("preserve_order", preserve_order_, true);
    pnh_.param<std::string>("delay_clock", delay_clock_, "ros");
    pnh_.param<double>("timer_period_ms", timer_period_ms_, 1.0);
    pnh_.param<int>("subscriber_queue_size", subscriber_queue_size_, 200);
    pnh_.param<int>("publisher_queue_size", publisher_queue_size_, 200);
    pnh_.param<int>("log_every_n", log_every_n_, 200);
    pnh_.param<bool>("fault_log_enable", fault_log_enable_, false);
    pnh_.param<std::string>("fault_log_path", fault_log_path_, "fault_events.csv");
    pnh_.param<int>("fault_log_flush_every", fault_log_flush_every_, 50);
    // V04b: decouple the whole-image statistics scan from event-CSV logging so
    // "log off" does not silently disable the scan and vice versa. Default true
    // preserves the original V17 full-config behaviour (scan on with log on).
    pnh_.param<bool>("photo_stats_enable", photo_stats_enable_, true);
    pnh_.param<double>("gain", gain_, 1.0);
    pnh_.param<double>("saturate_strength", saturate_strength_, 255.0);
    // Geometric (motion-blur) modes: dose is the angular displacement during
    // exposure in degrees; all three kernels match the corner displacement
    // d = dose_rad * hypot((w-1)/2, (h-1)/2). 0 is the identity placebo.
    pnh_.param<double>("blur_dose_deg", blur_dose_deg_, 0.0);
    pnh_.param<int>("blur_samples", blur_samples_, 17);
    // Content-family modes: Gaussian low-pass, translation and snow_blob.
    // separable Gaussian low-pass, and whole-frame translation.
    pnh_.param<double>("gaussian_sigma", gaussian_sigma_, 0.0);
    pnh_.param<int>("translation_dx", translation_dx_, 0);
    // Local lens-snow occluder: soft haze disc + bokeh flakes + 0.2% speckle.
    pnh_.param<double>("snow_blob_radius", snow_blob_radius_, 0.0);
    pnh_.param<int>("snow_blob_flakes", snow_blob_flakes_, 0);
    pnh_.param<double>("snow_blob_haze", snow_blob_haze_, 0.30);
    pnh_.param<int>("snow_blob_seed", snow_blob_seed_, 20261127);
    // Benign Stage 2: thresholded unsharp mask (frozen 0.8 / 1.0 / 10).
    pnh_.param<double>("benign_amount", benign_amount_, 0.8);
    pnh_.param<double>("benign_sigma", benign_sigma_, 1.0);
    pnh_.param<int>("benign_threshold", benign_threshold_, 10);
    pnh_.param<double>("zoom_max", zoom_max_, 0.0);
    pnh_.param<std::string>("zoom_profile", zoom_profile_, "ramp");
    pnh_.param<double>("trans_ramp_dx", trans_ramp_dx_, 0.0);
    pnh_.param<double>("trans_ramp_dy", trans_ramp_dy_, 0.0);
    pnh_.param<std::string>("trans_profile", trans_profile_, "ramp");
    pnh_.param<double>("shear_max", shear_max_, 0.0);
    pnh_.param<double>("parallax_max", parallax_max_, 0.0);
    pnh_.param<double>("illum_max", illum_max_, 0.0);
    pnh_.param<std::string>("mask_shape", mask_shape_, "rect");
    pnh_.param<double>("mask_rel_cx", mask_rel_cx_, 0.5);
    pnh_.param<double>("mask_rel_cy", mask_rel_cy_, 0.5);
    pnh_.param<double>("mask_area_fraction", mask_area_fraction_, 0.1);

    if (select_stride_ < 1)
      throw std::runtime_error("select_stride must be >= 1");
    if (select_phase_ < 0 || select_phase_ >= select_stride_)
      throw std::runtime_error("select_phase must satisfy 0 <= select_phase < select_stride");
    mode_ = parseMode(mode_name_);
    if (mode_ == Mode::ContentLagTime && !(content_lag_s_ > 0.0))
      throw std::runtime_error("content_lag_time requires content_lag_s > 0");
    rng_.seed(static_cast<std::mt19937::result_type>(seed_));
  }

  void validateParameters() const
  {
    const std::vector<double> finite_values = {
        start_time_s_, end_time_s_, gain_, saturate_strength_, mask_area_fraction_,
        mask_rel_cx_, mask_rel_cy_, blur_dose_deg_, gaussian_sigma_};
    for (double value : finite_values)
      if (!std::isfinite(value)) throw std::invalid_argument("nonfinite photometric/window parameter");
    if (nh_.resolveName(input_topic_) == nh_.resolveName(output_topic_))
    {
      throw std::invalid_argument("input_topic and output_topic must differ to avoid a publish loop");
    }
    if (start_time_s_ < 0.0) throw std::invalid_argument("start_time_s must be >= 0");
    if (end_time_s_ >= 0.0 && end_time_s_ < start_time_s_)
    {
      throw std::invalid_argument("end_time_s must be negative (open ended) or >= start_time_s");
    }
    if (mode_ == Mode::TimestampDrift && end_time_s_ <= start_time_s_)
    {
      throw std::invalid_argument("timestamp_drift requires end_time_s > start_time_s");
    }
    if (mode_ == Mode::DeliveryBurst && end_time_s_ <= start_time_s_ && magnitude_ms_ <= 0.0)
    {
      throw std::invalid_argument("delivery_burst requires a valid time window or magnitude_ms > 0");
    }
    if (magnitude_ms_ < 0.0 && isDeliveryMode(mode_))
    {
      throw std::invalid_argument("delivery modes require magnitude_ms >= 0");
    }
    if (drop_probability_ < 0.0 || drop_probability_ > 1.0)
    {
      throw std::invalid_argument("drop_probability must be in [0, 1]");
    }
    if (burst_length_frames_ < 0) throw std::invalid_argument("burst_length_frames must be >= 0");
    if (history_lag_frames_ <= 0)
    {
      throw std::invalid_argument("history_lag_frames must be > 0");
    }
    if (mode_ == Mode::ContentReplay && replay_interval_s_ <= 0.0)
    {
      throw std::invalid_argument("content_replay requires replay_interval_s > 0");
    }
    if (isContentMode(mode_) && end_time_s_ <= start_time_s_)
    {
      throw std::invalid_argument("content modes require end_time_s > start_time_s");
    }
    if (isPhotometricMode(mode_) && end_time_s_ <= start_time_s_)
    {
      throw std::invalid_argument("photometric modes require end_time_s > start_time_s (finite fault window)");
    }
    if (isGeometricMode(mode_) && end_time_s_ <= start_time_s_)
    {
      throw std::invalid_argument("geometric modes require end_time_s > start_time_s (finite fault window)");
    }
    if (isGeometricMode(mode_))
    {
      if (blur_dose_deg_ < 0.0) throw std::invalid_argument("blur_dose_deg must be >= 0");
      if (blur_samples_ < 2) throw std::invalid_argument("blur_samples must be >= 2");
    }
    if (isContentFamilyMode(mode_) && end_time_s_ <= start_time_s_)
    {
      throw std::invalid_argument("content-family modes require end_time_s > start_time_s (finite fault window)");
    }
    if (isContentFamilyMode(mode_))
    {
      if (mode_ == Mode::GaussianBlur)
      {
        if (gaussian_sigma_ <= 0.0) throw std::invalid_argument("gaussian_blur requires gaussian_sigma > 0");
      }
      else if (mode_ == Mode::Translation)
      {
        if (translation_dx_ <= 0) throw std::invalid_argument("translation requires translation_dx > 0");
      }
      else if (mode_ == Mode::SnowBlob)
      {
        if (snow_blob_radius_ <= 0.0 || snow_blob_radius_ >= 1.0)
          throw std::invalid_argument("snow_blob requires snow_blob_radius in (0, 1)");
        if (snow_blob_flakes_ <= 0)
          throw std::invalid_argument("snow_blob requires snow_blob_flakes > 0");
        if (snow_blob_haze_ < 0.0 || snow_blob_haze_ > 1.0)
          throw std::invalid_argument("snow_blob requires snow_blob_haze in [0, 1]");
      }
      else if (mode_ == Mode::BenignSharpen)
      {
        if (benign_amount_ < 0.0 || benign_amount_ > 2.0)
          throw std::invalid_argument("benign_sharpen requires benign_amount in [0, 2]");
        if (benign_sigma_ <= 0.0)
          throw std::invalid_argument("benign_sharpen requires benign_sigma > 0");
        if (benign_threshold_ < 0 || benign_threshold_ > 255)
          throw std::invalid_argument("benign_sharpen requires benign_threshold in [0, 255]");
      }
      else if (mode_ == Mode::ZoomRamp)
      {
        if (std::abs(zoom_max_) < 1e-6 || zoom_max_ <= -0.5 || zoom_max_ >= 0.5)
          throw std::invalid_argument("zoom_ramp requires zoom_max in (-0.5, 0.5) \ {0}");
      }
      else if (mode_ == Mode::TransRamp)
      {
        if (std::abs(trans_ramp_dx_) < 1e-6 && std::abs(trans_ramp_dy_) < 1e-6)
          throw std::invalid_argument("trans_ramp requires nonzero trans_ramp_dx or trans_ramp_dy");
      }
      else if (mode_ == Mode::ShearOsc)
      {
        if (std::abs(shear_max_) < 1e-6) throw std::invalid_argument("shear_osc2s requires nonzero shear_max");
      }
      else if (mode_ == Mode::ParallaxOsc)
      {
        if (std::abs(parallax_max_) < 1e-6) throw std::invalid_argument("parallax_osc2s requires nonzero parallax_max");
      }
      else if (mode_ == Mode::IllumGradOsc)
      {
        if (std::abs(illum_max_) < 1e-6) throw std::invalid_argument("illum_osc2s requires nonzero illum_max");
      }
      else if (translation_dx_ <= 0)
      {
        throw std::invalid_argument("translation requires translation_dx > 0");
      }
    }
    if (mode_ == Mode::GainGlobal && gain_ <= 0.0)
    {
      throw std::invalid_argument("gain_global requires gain > 0");
    }
    if (mode_ == Mode::SaturateRegion)
    {
      if (mask_area_fraction_ <= 0.0 || mask_area_fraction_ > 1.0)
      {
        throw std::invalid_argument("mask_area_fraction must be in (0, 1]");
      }
      if (mask_shape_ != "rect" && mask_shape_ != "ellipse")
      {
        throw std::invalid_argument("mask_shape must be 'rect' or 'ellipse'");
      }
      if (mask_rel_cx_ < 0.0 || mask_rel_cx_ > 1.0 ||
          mask_rel_cy_ < 0.0 || mask_rel_cy_ > 1.0)
      {
        throw std::invalid_argument("mask_rel_cx/mask_rel_cy must be in [0, 1]");
      }
      if (saturate_strength_ < 0.0) throw std::invalid_argument("saturate_strength must be >= 0");
    }
    if (timer_period_ms_ <= 0.0) throw std::invalid_argument("timer_period_ms must be > 0");
    if (subscriber_queue_size_ <= 0 || publisher_queue_size_ <= 0)
    {
      throw std::invalid_argument("subscriber/publisher queue sizes must be > 0");
    }
    if (delay_clock_ != "ros" && delay_clock_ != "wall")
    {
      throw std::invalid_argument("delay_clock must be 'ros' or 'wall'");
    }
    if (fault_log_flush_every_ < 0) throw std::invalid_argument("fault_log_flush_every must be >= 0");
  }

  // N9: per-frame fault ground truth. Defaults to disabled; when disabled there is
  // no file and no per-frame work, so the passthrough/injection paths are unchanged.
  void openFaultLog()
  {
    if (!fault_log_enable_) return;
    fault_log_.open(fault_log_path_.c_str());
    if (!fault_log_.is_open())
    {
      throw std::runtime_error("cannot open fault_log_path: " + fault_log_path_);
    }
    fault_log_ << "# camera_fault_injector fault_events.csv\n";
    fault_log_ << "# mode=" << mode_name_ << " input=" << input_topic_
               << " output=" << output_topic_ << "\n";
    fault_log_ << "# start_time_s=" << start_time_s_ << " end_time_s=" << end_time_s_
               << " magnitude_ms=" << magnitude_ms_ << "\n";
    fault_log_ << "# burst_length_frames=" << burst_length_frames_
               << " drop_probability=" << drop_probability_
               << " seed=" << seed_
               << " drift_hold_after_end=" << (drift_hold_after_end_ ? 1 : 0)
               << " delay_clock=" << delay_clock_
               << " preserve_order=" << (preserve_order_ ? 1 : 0)
               << " history_lag_frames=" << history_lag_frames_
               // P3 fix: history now holds raw input arrivals, so the lag is a
               // count of RAW frames regardless of select_stride. Old-protocol
               // CSVs (which lack this marker) used the same semantics anyway.
               << " history_semantics=raw_input_frames"
               << " select_stride=" << select_stride_
               << " select_phase=" << select_phase_
               << " replay_interval_s=" << replay_interval_s_
               // v2.1 决定二：按时间取源的参数与规则名。只在 content_lag_time 下有意义，
               // 其余模式保持 -1 / none，避免把新语义贴到旧协议的结果上。
               << " content_lag_s=" << content_lag_s_
               << " lag_time_margin_s=" << lag_time_margin_s_
               << " lag_rule="
               << (mode_ == Mode::ContentLagTime ? "time_max_le_target_minus_lag" : "none")
               << " source_pool="
               << (mode_ == Mode::ContentLagTime ? "raw_camera_stream" : "none");
    if (isPhotometricMode(mode_))
    {
      fault_log_ << " gain=" << gain_
                 << " saturate_strength=" << saturate_strength_
                 << " mask_shape=" << mask_shape_
                 << " mask_rel_cx=" << mask_rel_cx_
                 << " mask_rel_cy=" << mask_rel_cy_
                 << " mask_area_fraction=" << mask_area_fraction_;
    }
    fault_log_ << " photo_stats_version=" << (photo_stats_enable_ ? 2 : 1)
               << " sat_frac_semantics=legacy_transform_saturated_channels_over_payload_bytes\n";
    fault_log_
        << "seq,t_orig_s,t_rel_s,in_window,action,stamp_out_s,delay_s,due_time_s,"
        << "random_draw,published,content_source_seq,content_source_stamp_s,"
        << "content_age_frames,content_age_s,sat_frac,input_sat_frac,"
        << "output_sat_frac,changed_pixel_frac,mask_pixel_frac,"
              // 以下 8 列是 v2.1 追加列。时间一律写整数纳秒（纪元约 1.65e9 s，
              // 乘 1e9 后仍在 int64 内），避免四位小数打印把 0.3000 与 0.299973
              // 之间的差别抹掉 —— 那正是 V07/D-12 出错的直接原因。
              << "t_orig_ns,content_source_ns,requested_lag_ns,actual_age_ns,"
              << "lag_rule,lag_excess_ns,source_pool,semantic_gap\n";
    fault_log_.flush();
    ROS_INFO_STREAM("camera_fault_injector fault_events -> " << fault_log_path_);
  }

  void logFaultEvent(const double t_orig_s, const double t_rel_s, const std::string &action,
                     const double stamp_out_s, const double delay_s, const double due_time_s,
                     const double random_draw, const bool published,
                     const std::uint64_t content_source_seq = 0,
                     const double content_source_stamp_s = std::numeric_limits<double>::quiet_NaN(),
                     const double sat_frac = 0.0,
                     const double input_sat_frac = std::numeric_limits<double>::quiet_NaN(),
                     const double output_sat_frac = std::numeric_limits<double>::quiet_NaN(),
                     const double changed_pixel_frac = std::numeric_limits<double>::quiet_NaN(),
                     const double mask_pixel_frac = std::numeric_limits<double>::quiet_NaN(),
                     const ContentLogMeta &meta = ContentLogMeta())
  {
    if (!fault_log_enable_) return;
    const bool has_content_source = content_source_seq > 0 &&
                                    !std::isnan(content_source_stamp_s);
    const std::uint64_t source_seq = has_content_source ? content_source_seq : received_count_;
    const double source_stamp_s = has_content_source ? content_source_stamp_s : t_orig_s;
    const std::uint64_t content_age_frames = received_count_ >= source_seq ?
                                             received_count_ - source_seq : 0;
    const double content_age_s = t_orig_s - source_stamp_s;
    fault_log_ << received_count_ << ","
               << std::fixed << std::setprecision(6)
               << t_orig_s << "," << t_rel_s << ","
               << (inFaultWindow(t_rel_s) ? 1 : 0) << ","
               << action << ","
               << stamp_out_s << ","
               << delay_s << ","
               << due_time_s << ","
               << random_draw << ","
               << (published ? 1 : 0) << ",";
    if (meta.semantic_gap)
    {
      // 语义缺口行没有源，这四列必须留空。若沿用 logFaultEvent 的"无源即填当前帧"
      // 兜底，缺口行会看起来像 content_age_s=0.000000 的正常替换，缺口就被读没了。
      fault_log_ << ",,,,";
    }
    else
    {
      fault_log_ << source_seq << ","
                 << source_stamp_s << ","
                 << content_age_frames << ","
                 << content_age_s << ",";
    }
    fault_log_ << sat_frac << "," << input_sat_frac << "," << output_sat_frac << ","
               << changed_pixel_frac << "," << mask_pixel_frac << ","
               // v2.1 追加列。target 时间优先用调用方给的原始整数纳秒；
               // 没有整数来源的回调点（delay/drop 等）退回由 double 秒回转，
               // 那些行不参与 (s <= t − L) 的边界判定，回转误差 ~百纳秒可忽略。
               << ((meta.target_ns >= 0) ? meta.target_ns : secondsToNsec(t_orig_s)) << ","
               << meta.source_ns << ","
               << meta.requested_lag_ns << ","
               << meta.actual_age_ns << ","
               << meta.lag_rule << ","
               << meta.lag_excess_ns << ","
               << meta.source_pool << ","
               << (meta.semantic_gap ? 1 : 0) << "\n";
    ++fault_log_rows_;
    if (fault_log_flush_every_ > 0 &&
        fault_log_rows_ % static_cast<std::uint64_t>(fault_log_flush_every_) == 0)
    {
      fault_log_.flush();
    }
  }

  double relativeSequenceTime(const sensor_msgs::ImageConstPtr &message)
  {
    ros::Time sample_stamp = message->header.stamp;
    if (sample_stamp.isZero())
    {
      sample_stamp = ros::Time::now();
      ROS_WARN_THROTTLE(1.0, "image has a zero header stamp; using ros::Time::now() for fault-window timing");
    }
    if (!have_first_stamp_)
    {
      first_stamp_ = sample_stamp;
      have_first_stamp_ = true;
    }
    return sample_stamp.toSec() - first_stamp_.toSec();
  }

  bool inFaultWindow(const double relative_time_s) const
  {
    return relative_time_s >= start_time_s_ &&
           (end_time_s_ < 0.0 || relative_time_s < end_time_s_);
  }

  double timestampOffsetSeconds(const double relative_time_s) const
  {
    const double magnitude_s = magnitude_ms_ / 1000.0;
    if (mode_ == Mode::TimestampFixed) return magnitude_s;
    if (mode_ == Mode::TimestampStep) return inFaultWindow(relative_time_s) ? magnitude_s : 0.0;
    if (mode_ != Mode::TimestampDrift) return 0.0;

    if (relative_time_s < start_time_s_) return 0.0;
    if (relative_time_s >= end_time_s_)
    {
      return drift_hold_after_end_ ? magnitude_s : 0.0;
    }
    const double alpha = (relative_time_s - start_time_s_) / (end_time_s_ - start_time_s_);
    return magnitude_s * std::max(0.0, std::min(1.0, alpha));
  }

  bool shouldDrop(const double relative_time_s, double *draw_out)
  {
    if (draw_out) *draw_out = std::numeric_limits<double>::quiet_NaN();
    if (!inFaultWindow(relative_time_s)) return false;

    if (mode_ == Mode::DropRandom)
    {
      const double draw = uniform_(rng_);
      if (draw_out) *draw_out = draw;
      return draw < drop_probability_;
    }

    if (mode_ == Mode::DropBurst)
    {
      if (burst_length_frames_ == 0) return true;
      if (burst_dropped_count_ < static_cast<std::uint64_t>(burst_length_frames_))
      {
        ++burst_dropped_count_;
        return true;
      }
    }
    return false;
  }

  double clockNowSeconds() const
  {
    if (delay_clock_ == "wall") return ros::WallTime::now().toSec();
    return ros::Time::now().toSec();
  }

  double deliveryDelaySeconds(const double relative_time_s) const
  {
    if (!inFaultWindow(relative_time_s)) return 0.0;

    if (mode_ == Mode::DeliveryDelay) return magnitude_ms_ / 1000.0;
    if (mode_ != Mode::DeliveryBurst) return 0.0;

    if (end_time_s_ > relative_time_s)
    {
      return end_time_s_ - relative_time_s;
    }
    return magnitude_ms_ / 1000.0;
  }

  // NEW-PROTOCOL (P3): the history must follow the RAW input stream. Selection
  // is an early return in imageCallback, so if this were only fed by frames that
  // passed selection, `history_lag_frames` would count SELECTED frames and
  // "12 frames" would silently mean 1.2 s instead of 0.30 s (18 号方案 §92).
  // Hence the caller records every raw arrival, and retention is bounded by a
  // TIME horizon (rate-agnostic) rather than by a frame count: a count chosen
  // from the 40 Hz stream would be wrong on any other input rate.
  static constexpr double kHistoryNominalPeriodS = 0.1;  // assume input >= 10 Hz
  static constexpr double kHistoryMarginS = 1.0;
  static constexpr std::size_t kHistoryHardCap = 20000;

  BufferedImage makeEntry(const sensor_msgs::ImageConstPtr &message) const
  {
    BufferedImage entry;
    entry.receive_seq = received_count_;
    entry.original_stamp_s = message->header.stamp.toSec();
    entry.stamp_ns = stampToNsec(message->header.stamp);
    entry.message = message;
    return entry;
  }

  void rememberRawImage(const sensor_msgs::ImageConstPtr &message)
  {
    history_.push_back(makeEntry(message));
    if (mode_ == Mode::ContentLagTime)
    {
      // 按时间取源：保留窗口以「已见最大时间戳」为锚，而不是「最后一次到达」。
      // 乱序到达的旧帧若把锚点拖回去，保留集合就取决于到达顺序而非时间，
      // 边界的可复现性随之丧失。
      double max_s = history_.back().original_stamp_s;
      for (const auto &entry : history_)
      {
        max_s = std::max(max_s, entry.original_stamp_s);
      }
      const double horizon_s = content_lag_s_ + lag_time_margin_s_;
      while (history_.size() > 1 &&
             (history_.size() > kHistoryHardCap ||
              (max_s - history_.front().original_stamp_s) > horizon_s))
      {
        history_.pop_front();
      }
      return;
    }
    const double newest_s = history_.back().original_stamp_s;
    const double horizon_s = history_lag_frames_ * kHistoryNominalPeriodS + kHistoryMarginS;
    while (history_.size() > 1 &&
           (history_.size() > kHistoryHardCap ||
            (newest_s - history_.front().original_stamp_s) > horizon_s))
    {
      history_.pop_front();
    }
  }

  // Count-based lookup: `history_lag_frames_` counts RAW input frames back.
  // The "- 1" is load-bearing. The legacy code recorded the current frame at the
  // END of handling, so history_.back() was the previous frame and lag=1 meant
  // "previous". imageCallback now records the arrival up front, so back() is the
  // CURRENT frame; history_[size - lag - 1] is exactly the element the legacy
  // code returned, keeping old-protocol configs bit-identical.
  const BufferedImage *laggedSource() const
  {
    const std::size_t lag = static_cast<std::size_t>(history_lag_frames_);
    if (history_.size() < lag + 1) return nullptr;
    return &history_[history_.size() - lag - 1];
  }

  // 按时间取源（v2.1 决定二）：取缓存内满足 stamp_ns <= target_ns - lag_ns 的最大时间戳。
  // - 比较在整数纳秒上做，"相等"落在哪一侧由整数决定，与 double 舍入无关。
  // - 同一时间戳重复到达时取 receive_seq 较大者（即最后到达的那个），重复处理显式且确定。
  // - 乱序到达不改变结果：全缓存扫描，不依赖到达顺序。
  // - 找不到合格源时返回 nullptr，由调用方按**语义缺口**显式记录，绝不退回按帧或用
  //   最新的帧顶替 —— 那样会把"源池不足"伪装成正常的一帧。
  // 过剩量按构造有界：所选 s 是 <= 阈值 的最大时间戳，阈值之上若还有源帧 s'，则
  // excess = t - s - L = (t - L) - s < s' - s，即严格小于源帧间隔。
  const BufferedImage *laggedSourceByTime(const std::int64_t target_ns,
                                          const std::int64_t lag_ns,
                                          std::int64_t *const out_age_ns,
                                          std::int64_t *const out_excess_ns) const
  {
    const std::int64_t threshold_ns = target_ns - lag_ns;
    const BufferedImage *best = nullptr;
    for (const auto &entry : history_)
    {
      if (entry.stamp_ns > threshold_ns) continue;
      if (best == nullptr || entry.stamp_ns > best->stamp_ns ||
          (entry.stamp_ns == best->stamp_ns && entry.receive_seq > best->receive_seq))
      {
        best = &entry;
      }
    }
    if (best == nullptr) return nullptr;
    if (out_age_ns != nullptr) *out_age_ns = target_ns - best->stamp_ns;
    if (out_excess_ns != nullptr) *out_excess_ns = threshold_ns - best->stamp_ns;
    return best;
  }

  bool shouldReplayContent(const double relative_time_s)
  {
    if (!inFaultWindow(relative_time_s)) return false;
    const double elapsed_s = std::max(0.0, relative_time_s - start_time_s_);
    const std::int64_t bucket = static_cast<std::int64_t>(std::floor(elapsed_s / replay_interval_s_ + 1e-9));
    if (bucket == last_replay_bucket_) return false;
    last_replay_bucket_ = bucket;
    return true;
  }

  void publishContentSubstitution(const sensor_msgs::ImageConstPtr &current,
                                  const BufferedImage &source,
                                  const double relative_time_s,
                                  const std::string &action,
                                  const ContentLogMeta &meta = ContentLogMeta())
  {
    // Keep the current transport identity (seq/stamp/frame_id) while replacing
    // only the image payload and its layout metadata with historical content.
    // A timestamp/inter-arrival watchdog therefore sees a normal stream.
    sensor_msgs::ImagePtr changed(new sensor_msgs::Image(*source.message));
    changed->header = current->header;
    ++modified_content_count_;
    logFaultEvent(current->header.stamp.toSec(), relative_time_s, action,
                  current->header.stamp.toSec(), 0.0, 0.0,
                  std::numeric_limits<double>::quiet_NaN(), true,
                  source.receive_seq, source.original_stamp_s,
                  0.0,
                  std::numeric_limits<double>::quiet_NaN(),
                  std::numeric_limits<double>::quiet_NaN(),
                  std::numeric_limits<double>::quiet_NaN(),
                  std::numeric_limits<double>::quiet_NaN(),
                  meta);
    publish(changed);
  }

  // 语义缺口（在故障窗内但缓存中没有合格源）必须与"正常输出当前帧"在表上可分。
  // 用这个薄包装避免把十几个默认参数铺在调用点上。
  void logContentGapEvent(const double t_orig_s, const double t_rel_s,
                          const std::string &action, const ContentLogMeta &meta)
  {
    logFaultEvent(t_orig_s, t_rel_s, action, t_orig_s, 0.0, 0.0,
                  std::numeric_limits<double>::quiet_NaN(), true,
                  0, std::numeric_limits<double>::quiet_NaN(),
                  0.0,
                  std::numeric_limits<double>::quiet_NaN(),
                  std::numeric_limits<double>::quiet_NaN(),
                  std::numeric_limits<double>::quiet_NaN(),
                  std::numeric_limits<double>::quiet_NaN(),
                  meta);
  }

  void handleContentMode(const sensor_msgs::ImageConstPtr &message,
                         const double relative_time_s)
  {
    const double t_orig_s = message->header.stamp.toSec();
    const bool in_window = inFaultWindow(relative_time_s);
    const BufferedImage *source = nullptr;
    std::string action = "pass";
    ContentLogMeta meta;

    if (in_window && mode_ == Mode::ContentFreeze)
    {
      // The freeze source is the last frame that passed SELECTION, not merely
      // the last raw arrival (those differ under the new protocol).
      if (!have_freeze_source_ && have_last_selected_)
      {
        freeze_source_ = last_selected_;
        have_freeze_source_ = true;
      }
      if (have_freeze_source_)
      {
        source = &freeze_source_;
        action = "content_freeze";
      }
    }
    else if (in_window && mode_ == Mode::ContentLag)
    {
      source = laggedSource();
      if (source) action = "content_lag";
    }
    else if (in_window && mode_ == Mode::ContentReplay && shouldReplayContent(relative_time_s))
    {
      source = laggedSource();
      if (source) action = "content_replay";
    }
    else if (in_window && mode_ == Mode::ContentLagTime)
    {
      const std::int64_t target_ns = stampToNsec(message->header.stamp);
      const std::int64_t lag_ns = secondsToNsec(content_lag_s_);
      std::int64_t age_ns = -1;
      std::int64_t excess_ns = -1;
      meta.target_ns = target_ns;
      meta.requested_lag_ns = lag_ns;
      meta.lag_rule = "time_max_le_target_minus_lag";
      meta.source_pool = "raw_camera_stream";
      source = laggedSourceByTime(target_ns, lag_ns, &age_ns, &excess_ns);
      if (source)
      {
        action = "content_lag_time";
        meta.source_ns = source->stamp_ns;
        meta.actual_age_ns = age_ns;
        meta.lag_excess_ns = excess_ns;
      }
      else
      {
        // 缓存里没有满足 s <= t − L 的源。按缺口显式记录并原样输出当前帧，
        // 不用最近帧冒充、不退回按帧回退：那两者都会让"源池不足"在表上消失。
        action = "content_lag_time_gap";
        meta.semantic_gap = true;
        ++content_lag_time_gap_count_;
      }
    }

    if (source)
    {
      publishContentSubstitution(message, *source, relative_time_s, action, meta);
    }
    else if (meta.semantic_gap)
    {
      ROS_WARN_STREAM_THROTTLE(1.0, "content_lag_time: no cached source with stamp <= t - "
                                        << content_lag_s_ << " s; publishing the current frame unchanged "
                                        << "(history=" << history_.size() << ") and logging a semantic gap");
      logContentGapEvent(t_orig_s, relative_time_s, action, meta);
      publish(message);
    }
    else
    {
      if (in_window && mode_ != Mode::ContentReplay)
      {
        ROS_WARN_STREAM_THROTTLE(1.0, "content fault has insufficient history; passing current frame "
                                 << received_count_ << " (history=" << history_.size()
                                 << ", need=" << history_lag_frames_ << ")");
      }
      logFaultEvent(t_orig_s, relative_time_s, "pass", t_orig_s, 0.0, 0.0,
                    std::numeric_limits<double>::quiet_NaN(), true);
      publish(message);
    }

    // The raw arrival is recorded in imageCallback, BEFORE the selection gate,
    // never a previously substituted output; that keeps lag/replay semantics
    // deterministic AND protocol-independent. Here we only mark the newest frame
    // that survived selection, which is what content_freeze must hold.
    last_selected_ = makeEntry(message);
    have_last_selected_ = true;
    maybeLogProgress(relative_time_s);
  }

  // V04 photometric modes. Transform only the payload; transport identity
  // (header stamp / frame_id / layout) is preserved so a timestamp or
  // inter-arrival watchdog still sees a normal stream.
  static std::size_t bytesPerPixel(const std::string &encoding)
  {
    if (encoding == "mono8" || encoding == "8UC1") return 1;
    if (encoding == "rgb8" || encoding == "bgr8" || encoding == "8UC3") return 3;
    return 0;  // unsupported (e.g. 16-bit / float)
  }

  void transformGlobalGain(sensor_msgs::ImagePtr &out, std::uint64_t &saturated_bytes) const
  {
    // out = clamp(round_half_up(p * gain), 0, 255). 8-bit payloads only.
    std::vector<std::uint8_t> &data = out->data;
    std::uint8_t lut[256];
    for (int p = 0; p < 256; ++p)
      lut[p] = p * gain_ >= 254.5 ? 255 : static_cast<std::uint8_t>(p * gain_ + 0.5);
    const std::size_t valid_row = out->width * bytesPerPixel(out->encoding);
    for (std::size_t y = 0; y < out->height; ++y)
    for (std::size_t x = 0; x < valid_row; ++x)
    {
      auto &value = data[y * out->step + x];
      value = lut[value];
      if (value == 255) ++saturated_bytes;
    }
  }

  void transformSaturateRegion(sensor_msgs::ImagePtr &out, std::uint64_t &saturated_bytes,
                              std::uint64_t &mask_pixels) const
  {
    // Region geometry is a pure function of (width, height, config): an integer
    // mask centred at (mask_rel_cx, mask_rel_cy) whose bounding box has the image
    // aspect ratio and encloses mask_area_fraction of the pixels. verify_photometric
    // mirrors this formula from the config and must reproduce the same mask.
    const std::size_t bpp = bytesPerPixel(out->encoding);
    if (bpp == 0) return;
    const int width = static_cast<int>(out->width);
    const int height = static_cast<int>(out->height);
    const double scale = std::sqrt(mask_area_fraction_);
    const double halfw = 0.5 * std::max(1.0, static_cast<double>(width) * scale - 1.0);
    const double halfh = 0.5 * std::max(1.0, static_cast<double>(height) * scale - 1.0);
    const double cx = mask_rel_cx_ * static_cast<double>(width - 1);
    const double cy = mask_rel_cy_ * static_cast<double>(height - 1);
    const bool ellipse = (mask_shape_ == "ellipse");
    std::vector<std::uint8_t> &data = out->data;
    const std::size_t step = out->step;
    for (int y = std::max(0, static_cast<int>(std::ceil(cy-halfh)));
         y <= std::min(height-1, static_cast<int>(std::floor(cy+halfh))); ++y)
    {
      const double dy = (static_cast<double>(y) - cy) / halfh;
      for (int x = std::max(0, static_cast<int>(std::ceil(cx-halfw)));
           x <= std::min(width-1, static_cast<int>(std::floor(cx+halfw))); ++x)
      {
        bool inside;
        if (ellipse)
        {
          const double dx = (static_cast<double>(x) - cx) / halfw;
          inside = (dx * dx + dy * dy) <= 1.0;
        }
        else
        {
          inside = std::abs(static_cast<double>(x) - cx) <= halfw &&
                   std::abs(static_cast<double>(y) - cy) <= halfh;
        }
        if (!inside) continue;
        ++mask_pixels;
        std::uint8_t *pixel = &data[static_cast<std::size_t>(y) * step +
                                    static_cast<std::size_t>(x) * bpp];
        for (std::size_t c = 0; c < bpp; ++c)
        {
          const double v = static_cast<double>(pixel[c]) + saturate_strength_;
          if (v >= 254.5)
          {
            pixel[c] = 255;
            ++saturated_bytes;
          }
          else
          {
            pixel[c] = static_cast<std::uint8_t>(v + 0.5);
          }
        }
      }
    }
  }

  void handlePhotometricMode(const sensor_msgs::ImageConstPtr &message,
                             const double relative_time_s)
  {
    const double t_orig_s = message->header.stamp.toSec();
    const bool in_window = inFaultWindow(relative_time_s);
    std::string action = "pass";
    double sat_frac = 0.0;
    std::uint64_t mask_pixels = 0;
    const std::size_t bpp = bytesPerPixel(message->encoding);
    if (bpp && (message->width == 0 || message->height == 0 ||
        message->step < message->width * bpp ||
        message->data.size() != static_cast<std::size_t>(message->step) * message->height))
      throw std::runtime_error("invalid image layout for photometric processing");
    sensor_msgs::ImageConstPtr out_message = message;

    if (in_window)
    {
      if (bpp == 0)
      {
        ROS_ERROR_STREAM_THROTTLE(1.0, "photometric mode unsupported for encoding '"
                                  << message->encoding << "'; passing frame unchanged");
      }
      else
      {
        sensor_msgs::ImagePtr changed(new sensor_msgs::Image(*message));
        std::uint64_t saturated_bytes = 0;
        if (mode_ == Mode::GainGlobal) {
          transformGlobalGain(changed, saturated_bytes);
          mask_pixels = static_cast<std::uint64_t>(message->width) * message->height;
        }
        else transformSaturateRegion(changed, saturated_bytes, mask_pixels);
        const std::size_t total = changed->data.size();
        sat_frac = total ? static_cast<double>(saturated_bytes) / static_cast<double>(total) : 0.0;
        ++modified_content_count_;
        out_message = changed;
        action = mode_name_;
      }
    }

    double input_sf = std::numeric_limits<double>::quiet_NaN(), output_sf = input_sf;
    double changed_pf = input_sf, mask_pf = input_sf;
    // V04b: scan when photo stats are enabled, independent of event-CSV logging.
    // logFaultEvent still writes only when fault_log_enable_, so with
    // photo_stats_enable_=true and fault_log_enable_=false the scan runs and the
    // result is discarded (isolates scan cost); with photo_stats_enable_=false the
    // scan path is skipped entirely and the stats columns stay NaN.
    if (photo_stats_enable_ && bpp) {
      std::uint64_t input_sat = 0, output_sat = 0, changed_pixels = 0;
      for (std::size_t y = 0; y < message->height; ++y)
      for (std::size_t x = 0; x < message->width; ++x) {
        bool changed = false;
        for (std::size_t c = 0; c < bpp; ++c) {
          const auto i = y * message->step + x * bpp + c;
          input_sat += message->data[i] == 255;
          output_sat += out_message->data[i] == 255;
          changed = changed || message->data[i] != out_message->data[i];
        }
        changed_pixels += changed;
      }
      const double pixels = static_cast<double>(message->width) * message->height;
      input_sf = input_sat / (pixels * bpp);
      output_sf = output_sat / (pixels * bpp);
      changed_pf = changed_pixels / pixels;
      mask_pf = mask_pixels / pixels;
    }
    logFaultEvent(t_orig_s, relative_time_s, action, t_orig_s, 0.0, 0.0,
                  std::numeric_limits<double>::quiet_NaN(), true, 0,
                  std::numeric_limits<double>::quiet_NaN(), sat_frac,
                  input_sf, output_sf, changed_pf, mask_pf);
    publish(out_message);
    maybeLogProgress(relative_time_s);
  }

  void transformMotionBlur(sensor_msgs::ImagePtr &out) const
  {
    if (bytesPerPixel(out->encoding) != 1) return;
    MotionBlurKind kind = MotionBlurKind::Linear;
    if (mode_ == Mode::MotionBlurRot) kind = MotionBlurKind::Rot;
    else if (mode_ == Mode::MotionBlurRadial) kind = MotionBlurKind::Radial;
    std::vector<std::uint8_t> dst(out->data.size());
    applyMotionBlurMono8(out->data.data(), static_cast<int>(out->width),
                         static_cast<int>(out->height), out->step,
                         kind, blur_dose_deg_, blur_samples_, dst.data());
    out->data.swap(dst);
  }

  // Geometric content modes: the payload is transformed by a camera-motion
  // blur, but the transport identity (stamp / frame_id / layout) is untouched,
  // exactly like the photometric modes. mono8/8UC1 only; other encodings pass
  // through with an explicit error rather than silently dropping the fault.
  void handleGeometricMode(const sensor_msgs::ImageConstPtr &message,
                           const double relative_time_s)
  {
    const double t_orig_s = message->header.stamp.toSec();
    const bool in_window = inFaultWindow(relative_time_s);
    const std::size_t bpp = bytesPerPixel(message->encoding);
    sensor_msgs::ImageConstPtr out_message = message;
    std::string action = "pass";

    if (in_window)
    {
      if (bpp != 1)
      {
        ROS_ERROR_STREAM_THROTTLE(1.0, "geometric mode supports mono8/8UC1 only; encoding '"
                                  << message->encoding << "'; passing frame unchanged");
      }
      else if (message->width == 0 || message->height == 0 ||
               message->step < message->width ||
               message->data.size() != static_cast<std::size_t>(message->step) * message->height)
      {
        throw std::runtime_error("invalid image layout for geometric processing");
      }
      else
      {
        sensor_msgs::ImagePtr changed(new sensor_msgs::Image(*message));
        transformMotionBlur(changed);
        ++modified_content_count_;
        out_message = changed;
        action = mode_name_;
      }
    }

    logFaultEvent(t_orig_s, relative_time_s, action, t_orig_s, 0.0, 0.0,
                  std::numeric_limits<double>::quiet_NaN(), true);
    publish(out_message);
    maybeLogProgress(relative_time_s);
  }

  void transformContentFamily(sensor_msgs::ImagePtr &out, const double relative_time_s) const
  {
    if (bytesPerPixel(out->encoding) != 1) return;
    std::vector<std::uint8_t> dst(out->data.size());
    if (mode_ == Mode::BenignSharpen)
    {
      applyBenignSharpenMono8(out->data.data(), static_cast<int>(out->width),
                              static_cast<int>(out->height), out->step,
                              benign_amount_, benign_sigma_, benign_threshold_,
                              dst.data());
    }
    else if (mode_ == Mode::GaussianBlur)
    {
      applyGaussianMono8(out->data.data(), static_cast<int>(out->width),
                         static_cast<int>(out->height), out->step,
                         gaussian_sigma_, dst.data());
    }
    else if (mode_ == Mode::SnowBlob)
    {
      applySnowBlobMono8(out->data.data(), static_cast<int>(out->width),
                         static_cast<int>(out->height), out->step,
                         snow_blob_radius_, snow_blob_flakes_, snow_blob_haze_,
                         static_cast<std::uint32_t>(snow_blob_seed_), dst.data());
    }
    else if (mode_ == Mode::ZoomRamp)
    {
      const double dur = std::max(1e-6, end_time_s_ - start_time_s_);
      const double u = std::min(1.0, std::max(0.0, (relative_time_s - start_time_s_) / dur));
      double eps = zoom_max_ * u;
      if (zoom_profile_ == "const") eps = zoom_max_;
      else if (zoom_profile_ == "sine") eps = zoom_max_ * std::sin(2.0 * M_PI * u);
      else if (zoom_profile_ == "osc2s") eps = zoom_max_ * std::sin(M_PI * (relative_time_s - start_time_s_));
      applyZoomMono8(out->data.data(), static_cast<int>(out->width),
                     static_cast<int>(out->height), out->step, eps, dst.data());
    }
    else if (mode_ == Mode::TransRamp)
    {
      const double dur = std::max(1e-6, end_time_s_ - start_time_s_);
      const double u = std::min(1.0, std::max(0.0, (relative_time_s - start_time_s_) / dur));
      const double s = (trans_profile_ == "osc2s") ? std::sin(M_PI * (relative_time_s - start_time_s_)) : u;
      applySubpixelTranslationMono8(out->data.data(), static_cast<int>(out->width),
                                    static_cast<int>(out->height), out->step,
                                    trans_ramp_dx_ * s, trans_ramp_dy_ * s, dst.data());
    }
    else if (mode_ == Mode::ShearOsc)
    {
      const double s = std::sin(M_PI * (relative_time_s - start_time_s_));
      applyShearMono8(out->data.data(), static_cast<int>(out->width),
                      static_cast<int>(out->height), out->step, shear_max_ * s, dst.data());
    }
    else if (mode_ == Mode::ParallaxOsc)
    {
      const double s = std::sin(M_PI * (relative_time_s - start_time_s_));
      applyParallaxMono8(out->data.data(), static_cast<int>(out->width),
                         static_cast<int>(out->height), out->step, parallax_max_ * s, dst.data());
    }
    else if (mode_ == Mode::IllumGradOsc)
    {
      const double s = std::sin(M_PI * (relative_time_s - start_time_s_));
      applyIllumGradMono8(out->data.data(), static_cast<int>(out->width),
                          static_cast<int>(out->height), out->step, illum_max_ * s, dst.data());
    }
    else
    {
      applyTranslationMono8(out->data.data(), static_cast<int>(out->width),
                            static_cast<int>(out->height), out->step,
                            translation_dx_, dst.data());
    }
    out->data.swap(dst);
  }

  // Content-family modes: Gaussian low-pass, translation and snow_blob.
  // whole-frame translation. Same transport identity as the other content
  // modes: stamp / frame_id / layout untouched; mono8/8UC1 only.
  void handleContentFamilyMode(const sensor_msgs::ImageConstPtr &message,
                               const double relative_time_s)
  {
    const double t_orig_s = message->header.stamp.toSec();
    const bool in_window = inFaultWindow(relative_time_s);
    const std::size_t bpp = bytesPerPixel(message->encoding);
    sensor_msgs::ImageConstPtr out_message = message;
    std::string action = "pass";

    if (in_window)
    {
      if (bpp != 1)
      {
        ROS_ERROR_STREAM_THROTTLE(1.0, "content-family mode supports mono8/8UC1 only; encoding '"
                                  << message->encoding << "'; passing frame unchanged");
      }
      else if (message->width == 0 || message->height == 0 ||
               message->step < message->width ||
               message->data.size() != static_cast<std::size_t>(message->step) * message->height)
      {
        throw std::runtime_error("invalid image layout for content-family processing");
      }
      else
      {
        sensor_msgs::ImagePtr changed(new sensor_msgs::Image(*message));
        transformContentFamily(changed, relative_time_s);
        ++modified_content_count_;
        out_message = changed;
        action = mode_name_;
      }
    }

    logFaultEvent(t_orig_s, relative_time_s, action, t_orig_s, 0.0, 0.0,
                  std::numeric_limits<double>::quiet_NaN(), true);
    publish(out_message);
    maybeLogProgress(relative_time_s);
  }

  void imageCallback(const sensor_msgs::ImageConstPtr &message)
  {
    ++received_count_;
    const double relative_time_s = relativeSequenceTime(message);
    const double t_orig_s = message->header.stamp.toSec();

    // NEW-PROTOCOL: record the RAW arrival BEFORE the selection gate below, so
    // that history_lag_frames counts raw input frames under BOTH protocols and
    // "12 frames" keeps meaning "~0.30 s at 40 Hz" (18 号方案 §92). See
    // rememberRawImage() for why retention is bounded by time, not by a count.
    rememberRawImage(message);

    // NEW-PROTOCOL: select 1/select_stride of the raw stream by FIXED FRAME PHASE,
    // before any fault is applied, so faults act exactly on the frames that reach
    // the estimator. Non-selected frames are logged as "select_skip" so the
    // selected -> should-publish -> published audit chain stays in one log file.
    if (select_stride_ > 1)
    {
      const std::uint64_t stride = static_cast<std::uint64_t>(select_stride_);
      if ((received_count_ % stride) != static_cast<std::uint64_t>(select_phase_))
      {
        ++select_skipped_count_;
        logFaultEvent(t_orig_s, relative_time_s, "select_skip", t_orig_s, 0.0, 0.0,
                      std::numeric_limits<double>::quiet_NaN(), false);
        maybeLogProgress(relative_time_s);
        return;
      }
    }

    if (isGeometricMode(mode_))
    {
      handleGeometricMode(message, relative_time_s);
      return;
    }

    if (isContentFamilyMode(mode_))
    {
      handleContentFamilyMode(message, relative_time_s);
      return;
    }

    if (isPhotometricMode(mode_))
    {
      handlePhotometricMode(message, relative_time_s);
      return;
    }

    if (isContentMode(mode_))
    {
      handleContentMode(message, relative_time_s);
      return;
    }

    if (mode_ == Mode::DropRandom || mode_ == Mode::DropBurst)
    {
      double draw = std::numeric_limits<double>::quiet_NaN();
      const bool drop = shouldDrop(relative_time_s, &draw);
      if (drop)
      {
        ++dropped_count_;
        logFaultEvent(t_orig_s, relative_time_s, "drop", t_orig_s, 0.0, 0.0, draw, false);
        maybeLogProgress(relative_time_s);
        return;
      }
      logFaultEvent(t_orig_s, relative_time_s, "pass", t_orig_s, 0.0, 0.0, draw, true);
      publish(message);
      maybeLogProgress(relative_time_s);
      return;
    }

    if (mode_ == Mode::TimestampFixed || mode_ == Mode::TimestampStep ||
        mode_ == Mode::TimestampDrift)
    {
      const double offset_s = timestampOffsetSeconds(relative_time_s);
      if (std::abs(offset_s) <= std::numeric_limits<double>::epsilon())
      {
        logFaultEvent(t_orig_s, relative_time_s, "pass", t_orig_s, 0.0, 0.0,
                      std::numeric_limits<double>::quiet_NaN(), true);
        publish(message);
      }
      else
      {
        const double changed_stamp_s = t_orig_s + offset_s;
        if (changed_stamp_s < 0.0)
        {
          ROS_ERROR_STREAM_THROTTLE(1.0, "timestamp offset would create a negative stamp; dropping frame "
                                    << received_count_);
          ++dropped_count_;
          logFaultEvent(t_orig_s, relative_time_s, "drop", t_orig_s, 0.0, 0.0,
                        std::numeric_limits<double>::quiet_NaN(), false);
          return;
        }
        sensor_msgs::ImagePtr changed(new sensor_msgs::Image(*message));
        changed->header.stamp.fromSec(changed_stamp_s);
        ++modified_stamp_count_;
        logFaultEvent(t_orig_s, relative_time_s, "stamp", changed_stamp_s, 0.0, 0.0,
                      std::numeric_limits<double>::quiet_NaN(), true);
        publish(changed);
      }
      maybeLogProgress(relative_time_s);
      return;
    }

    if (isDeliveryMode(mode_))
    {
      schedule(message, deliveryDelaySeconds(relative_time_s));
      maybeLogProgress(relative_time_s);
      return;
    }

    logFaultEvent(t_orig_s, relative_time_s, "pass", t_orig_s, 0.0, 0.0,
                  std::numeric_limits<double>::quiet_NaN(), true);
    publish(message);
    maybeLogProgress(relative_time_s);
  }

  void schedule(const sensor_msgs::ImageConstPtr &message, const double delay_s)
  {
    double due_time_s = clockNowSeconds() + std::max(0.0, delay_s);
    if (preserve_order_ && have_last_due_time_)
    {
      due_time_s = std::max(due_time_s, last_due_time_s_);
    }

    // N9 ground truth: log the intended schedule now (receive order), even though
    // publication happens later on the drain timer. due_time_s shares the delay_clock.
    logFaultEvent(message->header.stamp.toSec(), relativeSequenceTime(message), "delay",
                  message->header.stamp.toSec(), std::max(0.0, delay_s), due_time_s,
                  std::numeric_limits<double>::quiet_NaN(), true);

    if (delay_s <= 0.0 && pending_.empty() &&
        (!have_last_due_time_ || due_time_s >= last_due_time_s_))
    {
      publish(message);
      have_last_due_time_ = false;
      return;
    }

    pending_.push(ScheduledImage{due_time_s, schedule_order_++, message});
    last_due_time_s_ = due_time_s;
    have_last_due_time_ = true;
    if (delay_s > 0.0) ++delayed_count_;
    drainQueue();
  }

  void drainQueue()
  {
    const double now_s = clockNowSeconds();
    constexpr double kTimerToleranceS = 1e-6;
    while (!pending_.empty() && pending_.top().due_time_s <= now_s + kTimerToleranceS)
    {
      publish(pending_.top().message);
      pending_.pop();
    }
    if (pending_.empty()) have_last_due_time_ = false;
  }

  void rosTimerCallback(const ros::TimerEvent &)
  {
    drainQueue();
  }

  void wallTimerCallback(const ros::WallTimerEvent &)
  {
    drainQueue();
  }

  void publish(const sensor_msgs::ImageConstPtr &message)
  {
    publisher_.publish(message);
    ++published_count_;
  }

  void maybeLogProgress(const double relative_time_s) const
  {
    if (log_every_n_ <= 0 || received_count_ % static_cast<std::uint64_t>(log_every_n_) != 0) return;
    ROS_INFO_STREAM("camera_fault_injector progress: t=" << std::fixed << std::setprecision(3)
                    << relative_time_s << " received=" << received_count_
                    << " published=" << published_count_
                    << " modified_stamp=" << modified_stamp_count_
                    << " modified_content=" << modified_content_count_
                    << " delayed=" << delayed_count_
                    << " dropped=" << dropped_count_
                    << " select_skipped=" << select_skipped_count_
                    << " pending=" << pending_.size());
  }

  ros::NodeHandle nh_;
  ros::NodeHandle pnh_;
  ros::Subscriber subscriber_;
  ros::Publisher publisher_;
  ros::Timer ros_timer_;
  ros::WallTimer wall_timer_;

  Mode mode_ = Mode::Passthrough;
  std::string mode_name_;
  std::string input_topic_;
  std::string output_topic_;
  std::string delay_clock_;
  double start_time_s_ = 0.0;
  double end_time_s_ = -1.0;
  double magnitude_ms_ = 0.0;
  double drop_probability_ = 0.0;
  double timer_period_ms_ = 1.0;
  double replay_interval_s_ = 1.0;
  int burst_length_frames_ = 0;
  int history_lag_frames_ = 1;
  // v2.1 决定二：按时间取源的滞后（秒）与保留余量（秒）。默认 -1 表示未配置，
  // content_lag_time 模式下必须显式给正数，否则 loadParameters 抛错。
  double content_lag_s_ = -1.0;
  double lag_time_margin_s_ = 1.0;
  int seed_ = 20260819;
  int subscriber_queue_size_ = 200;
  int publisher_queue_size_ = 200;
  int log_every_n_ = 200;
  bool drift_hold_after_end_ = true;
  bool preserve_order_ = true;

  // V04 photometric (pixel-value) modes.
  double gain_ = 1.0;
  double saturate_strength_ = 255.0;
  std::string mask_shape_ = "rect";  // "rect" or "ellipse"
  double mask_rel_cx_ = 0.5;
  double mask_rel_cy_ = 0.5;
  double mask_area_fraction_ = 0.1;

  // Geometric (motion-blur) modes.
  double blur_dose_deg_ = 0.0;
  int blur_samples_ = 17;

  // Content-family modes (Gaussian / translation / snow_blob).
  double gaussian_sigma_ = 0.0;
  int translation_dx_ = 0;
  // Local lens-snow occluder (snow_blob mode).
  double snow_blob_radius_ = 0.0;
  int snow_blob_flakes_ = 0;
  double snow_blob_haze_ = 0.30;
  int snow_blob_seed_ = 20261127;
  // Benign Stage 2: thresholded unsharp mask (frozen 0.8 / 1.0 / 10).
  double benign_amount_ = 0.8;
  double benign_sigma_ = 1.0;
  int benign_threshold_ = 10;
  double zoom_max_ = 0.0;
  std::string zoom_profile_ = "ramp";
  double trans_ramp_dx_ = 0.0;
  double trans_ramp_dy_ = 0.0;
  std::string trans_profile_ = "ramp";
  double shear_max_ = 0.0;
  double parallax_max_ = 0.0;
  double illum_max_ = 0.0;

  bool fault_log_enable_ = false;
  bool photo_stats_enable_ = true;
  std::string fault_log_path_;
  int fault_log_flush_every_ = 50;
  std::ofstream fault_log_;
  std::uint64_t fault_log_rows_ = 0;

  bool have_first_stamp_ = false;
  ros::Time first_stamp_;
  bool have_last_due_time_ = false;
  double last_due_time_s_ = 0.0;
  std::uint64_t schedule_order_ = 0;
  std::priority_queue<ScheduledImage, std::vector<ScheduledImage>, ScheduledLater> pending_;

  std::deque<BufferedImage> history_;  // raw input arrivals only (see rememberRawImage)
  bool have_last_selected_ = false;
  BufferedImage last_selected_;  // newest frame that passed the selection gate
  bool have_freeze_source_ = false;
  BufferedImage freeze_source_;
  std::int64_t last_replay_bucket_ = -1;

  std::mt19937 rng_;
  std::uniform_real_distribution<double> uniform_;
  int select_stride_ = 1;
  int select_phase_ = 0;
  std::uint64_t select_skipped_count_ = 0;
  std::uint64_t received_count_ = 0;
  std::uint64_t published_count_ = 0;
  std::uint64_t modified_stamp_count_ = 0;
  std::uint64_t modified_content_count_ = 0;
  std::uint64_t delayed_count_ = 0;
  std::uint64_t dropped_count_ = 0;
  std::uint64_t burst_dropped_count_ = 0;
  std::uint64_t content_lag_time_gap_count_ = 0;
};

}  // namespace camera_fault_injector

int main(int argc, char **argv)
{
  ros::init(argc, argv, "camera_fault_injector");
  try
  {
    camera_fault_injector::CameraFaultInjector injector;
    ros::spin();
  }
  catch (const std::exception &error)
  {
    ROS_FATAL_STREAM("camera_fault_injector failed: " << error.what());
    return 1;
  }
  return 0;
}
