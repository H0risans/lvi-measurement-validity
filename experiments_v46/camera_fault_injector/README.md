# camera_fault_injector

独立 ROS Noetic/catkin 图像故障注入包。节点订阅原始 `sensor_msgs/Image`，只在重映射图像话题上施加故障，不修改 LiDAR、IMU、GT 或原始 bag。

本包实现 N6–N8 的时序/传输/掉帧注入核心、N9 逐帧 `fault_events.csv`、N10 单案例集成脚本，以及 N13 的隐蔽历史内容故障。它不修改 FAST-LIVO2 源码、不修改 `run_one_seq.sh`、不复制改过的 bag。

## 支持模式

| `mode` | 行为 |
|---|---|
| `passthrough` | 原样转发，用于话题链路核验 |
| `timestamp_fixed` | 全程把图像 header stamp 加上 `magnitude_ms` |
| `timestamp_step` | 只在 `[start_time_s, end_time_s)` 内修改 header stamp |
| `timestamp_drift` | 从 start 到 end 线性累积至 `magnitude_ms`；默认结束后保持最终偏移 |
| `delivery_delay` | 故障窗内延迟发布，但 header stamp 保持原值 |
| `delivery_burst` | 故障窗内阻塞消息，并在窗口末端按原顺序释放；无有效窗口时用 `magnitude_ms` |
| `drop_random` | 故障窗内按 `drop_probability` 随机丢帧，`seed` 固定时可复现 |
| `drop_burst` | 从窗口起点连续丢 `burst_length_frames` 帧；该值为 0 时丢弃整个窗口 |
| `content_freeze` | 窗内持续输出最后一张窗前图像的内容，但保留每个当前输入帧的完整 header |
| `content_lag` | 窗内输出过去第 `history_lag_frames` 帧的图像内容，但保留当前 header |
| `content_replay` | 窗内每 `replay_interval_s` 替换一帧为历史内容，其余帧原样通过；历史深度由 `history_lag_frames` 指定 |
| `gain_global` | 窗内整帧 `out = clamp(round(p × gain), 0, 255)`（8-bit）；窗外像素不变。header/尺寸/编码原样 |
| `saturate_region` | 窗内对固定中心矩形/椭圆掩膜（`mask_shape`，中心 `mask_rel_cx/cy`，面积占比 `mask_area_fraction`）做 `out = clamp(p + saturate_strength, 0, 255)` → 区域饱和；窗外像素与 header 原样 |

`start_time_s/end_time_s` 均以首帧**原始 header stamp**为零点，而不是节点启动墙钟时间。因此同一 YAML 在 1.0× 和 0.5× bag 回放下命中同一段序列内容。

`gain_global` / `saturate_region` 是**光度（像素值）**模式：只改图像 payload，不改 header stamp、frame_id、编码或尺寸，因此时序/到达检测仍看到正常流；窗内仍逐帧 `publish`，消息数与输入一致。掩膜几何是 (宽, 高, 配置) 的纯函数，`verify_photometric_bag.py` 从输入像素与配置镜像重算期望变换，做窗内/窗外的逐字节对照。已饱和像素（输出 255）占比写入每行日志 `sat_frac`。

## fault_events.csv（N9，逐帧故障真值）

默认关闭（`fault_log_enable=false`，关闭时零行为变更）；启用后每个输入帧写一行，行按接收顺序排列，用于把故障真值与 FAST-LIVO2 健康 CSV 逐时间对齐。

```bash
roslaunch camera_fault_injector camera_fault_injector.launch \
  config:=/abs/path.yaml fault_log_enable:=true \
  fault_log_path:=/abs/path/fault_events.csv
```

列定义（前 4 行为 `#` 注释：mode/input/output/窗口/参数，第 5 行是表头）：

| 列 | 含义 |
|---|---|
| `seq` | 接收帧序号（1 起） |
| `t_orig_s` | 原始 header stamp（秒，bag 时间） |
| `t_rel_s` | 相对首帧原始 stamp 的时间（故障窗用同一零点） |
| `in_window` | 1 表示该帧落在 `[start_time_s, end_time_s)` |
| `action` | `pass` / `stamp` / `delay` / `drop` / `content_freeze` / `content_lag` / `content_replay` / `gain_global` / `saturate_region` |
| `stamp_out_s` | 输出 header stamp（timestamp 模式为修改后值，否则等于原始值） |
| `delay_s` | delivery 模式实际安排的延迟秒数，否则 0 |
| `due_time_s` | delivery 模式计划发布时刻（与 `delay_clock` 同钟），否则 0 |
| `random_draw` | drop_random 的均匀抽取值（同 seed 可复现性核验），否则 `nan` |
| `published` | 1 = 帧被发布（drop 为 0；delivery 记录的是**计划**发布） |
| `content_source_seq` | 输出图像载荷来自哪个接收帧；非内容故障等于当前 `seq` |
| `content_source_stamp_s` | 内容来源帧的原始 stamp |
| `content_age_frames` | 当前接收帧与内容来源帧之间的帧数差 |
| `content_age_s` | 当前原始 stamp 与内容来源 stamp 的时间差 |
| `sat_frac` | 光度模式已饱和像素（输出 255）占全帧比例；非光度模式为 0 |

注意：delivery 行在**调度决策时**按接收顺序写入，`due_time_s` 是该帧实际的计划发布时刻；分析侧可用 `due_time_s` 重建 FAST-LIVO2 实际收到的输出时间线。

## run_fault_case.sh（N10，单案例集成）

把注入器接入现有 run 流水线，一次跑一个可复现的故障案例并归档全部产物：

```bash
# 部署（与包一起复制到 src 顶层后，再把脚本放到 experiments/scripts）
scp -r camera_fault_injector nano@VM:~/catkin_ws/src/camera_fault_injector
scp scripts/run_fault_case.sh nano@VM:~/experiments/scripts/run_fault_case.sh

# 用法
run_fault_case.sh <bag> <seq> <label> <rate> <flush> <fault_config.yaml> [KEY=VAL ...]
```

脚本会：把 HILTI22.yaml 的 `img_topic` 指向 `/fault_injector/image_raw` → 用 `fault_config.yaml` 启动注入器（`taskset 0-1`，`fault_log_enable=true`）→ 启动 fast_livo mapping（`taskset 4-11`，health ON）→ 回放 bag → 停止 → 归档 `applied_HILTI22.yaml`、`applied_fault.yaml`、`fault_events.csv`、轨迹、健康 CSV 与两份日志到 `~/experiments/diag/<seq>__<label>/`。可复现性来自 fault 配置里的固定 `seed`：相同 bag+配置+seed → 相同注入时间线。

`USE_CLOCK=1` 时 `rosbag play --clock` 生效，配合注入器与 fast_livo 的 `/use_sim_time=true` 才能让 delivery 模式的毫秒强度在非 1× 回放下代表序列时间（timestamp_*/drop_* 模式不依赖 /clock，直接用 header stamp）。

N13 内容故障的代表性 case 可设置 `RECORD_IO=1`，脚本会额外归档 `content_io.bag`（原始输入+注入器输出），供 `verify_content_fault_bag.py` 做独立 payload 核验。该 bag 较大，不要求每个正式 run 都记录；完整验收脚本会自动记录并检查三种内容模式。

## 部署位置

这是一个独立 catkin 包，最终必须位于工作空间 `src` 的顶层。不能只把它嵌套在已有 `fast_livo` 包下面并期待 catkin 自动发现。

如果整个 Windows 仓库已复制到 `~/catkin_ws/src/fast_livo/`，可任选一种方式：

```bash
# 方式一：单独复制为同级包（最直接）
scp -r camera_fault_injector nano@VM:~/catkin_ws/src/camera_fault_injector

# 方式二：仓库已经复制后，将小包复制到 src 顶层
cp -a ~/catkin_ws/src/fast_livo/camera_fault_injector \
      ~/catkin_ws/src/camera_fault_injector
```

然后由用户在 VM 执行 `catkin_make`。

## 最小使用流程

1. 将 FAST-LIVO2 的 `common/img_topic` 临时改为 `/fault_injector/image_raw`。
2. 启动注入器：

```bash
source ~/catkin_ws/devel/setup.bash
roslaunch camera_fault_injector camera_fault_injector.launch \
  config:=/absolute/path/to/one_config.yaml
```

3. 再启动 FAST-LIVO2 和只读 rosbag 回放。不要让注入器的输入、输出话题相同，否则节点会拒绝启动。

示例配置位于 `config/`。运行前把配置快照与实验结果一起归档。

## 时间语义

- `timestamp_*`：只改变 header stamp，不延迟发布；不能称为网络/传输延迟。
- `delivery_*`：header stamp 保持不变，只改变到达时刻。
- `content_*`：消息数量、到达节奏和当前 header 均保持不变；节点只用历史帧替换图像载荷与布局字段。历史缓存始终跟随未修改的原始输入，绝不从已替换输出递归取图。
- `gain_global`/`saturate_region`：仅逐像素变换载荷，消息数量、header、编码、尺寸、到达节奏均不变。要求 `end_time_s > start_time_s`（有限窗口），因为光度故障没有"结束后保持"的等价物。
- `delay_clock: ros`：默认按 ROS time 调度；bag 使用 `/clock` 时，25 ms 表示 25 ms 序列时间，回放倍率不会改变故障强度。
- `delay_clock: wall`：按墙钟调度，仅用于明确需要模拟现实 CPU/网络等待的工程实验。
- `preserve_order: true`：避免延迟结束处后到帧越过尚未释放的帧；`delivery_burst` 会在解除阻塞时形成有序突发。

若需要让 `delivery_*` 的毫秒强度在 `rosbag play -r 0.5` 等非 1× 回放下仍代表序列时间，必须启用模拟时钟，例如先设 `/use_sim_time=true`，再用 `rosbag play --clock ...`。若没有 `/clock`，`delay_clock: ros` 会退化为当前 ROS 墙钟，故障的序列时间强度会随回放倍率变化。

## 运行核验

包在终端打印累计 `received/published/modified_stamp/modified_content/delayed/dropped/pending`；启用 `fault_log_enable` 时同时写逐帧 `fault_events.csv`。

建议至少人工核验：

```bash
rostopic hz /fault_injector/image_raw
rostopic echo -n 3 /fault_injector/image_raw/header
```

时间戳模式应看到 header 被修改；delivery 模式必须保持原 header；drop 模式的输出帧数应减少。内容模式不能只看 header：使用 `scripts/run_content_fault_acceptance.sh` 同时记录输入/输出，再由 `verify_content_fault_bag.py` 独立检查“输出 header=当前输入、输出 payload=日志声明的历史输入”。

光度模式同样不能只看 header（它本来就不改 header）：使用 `scripts/run_photometric_acceptance.sh` 记录输入+输出 bag，再由 `scripts/verify_photometric_bag.py` 从输入像素与配置独立重算窗内/窗外期望，做逐字节核对，并把帧级 `sat_frac` 与 `fault_events.csv` 关联。窗外与窗外的像素逐字节不变是独立验收的硬条件。

## N13-1 最小配置（内容模式）

- `exp14_content_freeze_{1s,3s}.yaml`
- `exp14_content_lag_{4f,12f}.yaml`
- `exp14_content_replay_1hz_lag{4f,12f}.yaml`

先在 exp14 单轮筛选这 6 个 case。只有共同时间网格指标出现明确损害的模式才生成 exp18 配置并进入跨序列复现；不要预先扩成全矩阵。

## V04 最小配置（光度模式）

- `exp14_gain_0p5.yaml`（g=0.5 整窗压暗）
- `exp14_gain_2p0.yaml`（g=2.0 整窗提亮+高亮饱和）
- `exp14_saturate_5pct.yaml`（中心矩形 5% 面积 +255 饱和）
- `exp14_saturate_20pct.yaml`（中心矩形 20% 面积 +255 饱和）

强度档先固定为 initial 剂量，独立验收（pixel 级 PASS）后这些配置即为 V05 首轮剂量。任一模式验收未过就不进入正式序列筛选。

VM 首次编译后，把仓库 `scripts/verify_fault_events.py`、`scripts/verify_content_fault_bag.py`、`scripts/run_content_fault_acceptance.sh`、`scripts/verify_photometric_bag.py` 和 `scripts/run_photometric_acceptance.sh` 同步到 `~/experiments/scripts/`，再运行内容/光度验收脚本。验收通过前不启动 6+4 个正式 exp14 case。
