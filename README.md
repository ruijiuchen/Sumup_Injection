# Sumup_Injection

累加注入信号脚本：将 `injection_list.txt` 中列出的所有注入 `.npz` 文件向频率轴（`frequencies`）投影，并叠加成 1 个总文件。

## 功能

1. 从 `injection_list.txt` 读入所有注入 npz 文件的**完整路径**（每行一个）
2. 逐个 `np.load` 读取每个 npz 文件的 3 个 key：
   - `frequencies` : 频率轴 (Hz)，直方图 bin 边界，长度 = n_freq + 1
   - `times`       : 时间轴 (s)
   - `psd_arrays`  : 功率谱密度二维数组 [时间 × 频率]，列数 = n_freq
3. 每个文件向 `frequencies` 投影（`psd_arrays` 在时间方向求和），得到一维谱
4. 所有文件的投影**逐点叠加**，输出 1 个总 npz 文件

## 依赖

- Python 3（推荐 3.8+）
- NumPy

```bash
pip install numpy
```

## 用法

### 直接运行

```bash
python Sumup_Injection.py
```

### 命令行参数

| 参数 | 默认值 | 说明 |
|---|---|---|
| `--list` | `injection_list.txt` | 注入文件列表路径 |
| `--outdir` | 脚本同级 `projections/` | 输出目录 |
| `--t_min` | `None` | 投影时间窗口下限 (s)，不设则用全部时间 |
| `--t_max` | `None` | 投影时间窗口上限 (s)，不设则用全部时间 |

### 示例

```bash
# 全部时间投影
python Sumup_Injection.py

# 仅投影 0.8 ~ 2.3 s 的时间窗口，输出到 my_projections/
python Sumup_Injection.py --t_min 0.8 --t_max 2.3 --outdir ./my_projections
```

### 通过 shell 脚本运行

```bash
bash Sumup_Injection.sh
```

`Sumup_Injection.sh` 内容（可按需修改时间窗口和输出目录）：

```bash
#!/bin/bash
python3 Sumup_Injection.py \
    --t_min 0 \
    --t_max 3 \
    --outdir ./my_projections
```

## 生成 injection_list.txt

`injection_list.txt` 每行是一个 npz 文件的**完整路径**（可用 `#` 开头注释，空行会跳过）。

当目录下文件非常多时，shell 通配符会报 `Argument list too long`，请用 `find` 生成列表：

```bash
find /mnt/nas_DAQRoom/analyzed_data/puyuan82_data/data/8243_TestModePY82_26-04-07_22-12-25/cutInjection \
     -maxdepth 1 -type f -name '8243_PY82ch1_0*.npz' | sort > injection_list.txt
```

## 输出

输出 1 个总文件（默认 `projections/sum_projection.npz`），内含两个数组：

| key | 形状 | 说明 |
|---|---|---|
| `frequencies` | (n_freq + 1,) | 频率 bin 边界 |
| `sum_projection` | (n_freq,) | 所有注入投影的叠加结果 |

读取结果：

```python
import numpy as np
data = np.load("projections/sum_projection.npz")
freq = data["frequencies"]
sum_proj = data["sum_projection"]
```
