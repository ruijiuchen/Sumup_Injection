#!/usr/bin/env python3
"""
累加注入信号脚本（Sumup Injection）

功能：
  1. 从 injection_list.txt 读入所有注入 npz 文件的完整路径
  2. 逐个 np.load 读取每个 npz 文件，取出 3 个 key：
       - frequencies : 频率轴 (Hz)，直方图 bin 边界，长度 = n_freq + 1
       - times       : 时间轴 (s)
       - psd_arrays  : 功率谱密度二维数组 [时间 × 频率]，列数 = n_freq
  3. 每个 npz 向 frequencies 投影（在时间方向求和），得到一维谱 projection
  4. 把所有文件的投影叠加成 1 个总的二维 npz 文件（含 frequencies + sum_projection）

用法：
    python Sumup_Injection.py
    python Sumup_Injection.py --t_min 0.8 --t_max 2.3     # 仅投影该时间窗口
    python Sumup_Injection.py --outdir ./projections       # 指定输出目录
"""

import os
import sys
import argparse
import numpy as np

# npz 文件的 3 个 key 名称
KEY_FREQUENCIES = 'frequencies'
KEY_TIMES       = 'times'
KEY_PSD         = 'psd_arrays'

# 投影结果文件里的 key 名称
KEY_SUM         = 'sum_projection'   # 全部文件叠加

LIST_FILE = 'injection_list.txt'


def read_injection_list(list_file=LIST_FILE):
    """读入 injection_list 中的文件名（每行一个 npz 路径，跳过空行和 # 注释）"""
    npz_files = []
    if not os.path.exists(list_file):
        print(f"错误: 找不到列表文件 {list_file}")
        sys.exit(1)

    with open(list_file, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                npz_files.append(line)

    print(f"从 {list_file} 读入 {len(npz_files)} 个注入文件")
    return npz_files


def project_to_frequencies(psd_array, times=None, t_min=None, t_max=None):
    """将 (time, freq) 的 psd 在时间方向投影（求和）到频率轴，返回一维数组。

    若指定 t_min / t_max，只对落在该时间窗口内的行做投影。
    注意：times 可能比 psd 行数多 1，按 psd 实际行数截取。
    """
    psd_array = np.asarray(psd_array, dtype=float)
    n_time = psd_array.shape[0]

    if t_min is None and t_max is None:
        return np.sum(psd_array, axis=0)

    if times is None:
        print("  警告: 指定了时间窗口但 times 为空，忽略时间过滤")
        return np.sum(psd_array, axis=0)

    # times 可能比 psd 行数多 1，截取到与 psd 行数一致
    t = np.asarray(times)[:n_time]
    mask = np.ones(n_time, dtype=bool)
    if t_min is not None:
        mask &= (t >= t_min)
    if t_max is not None:
        mask &= (t <= t_max)

    n_sel = int(mask.sum())
    if n_sel == 0:
        print("  警告: 时间窗口内没有数据点，返回全零投影")
        return np.zeros(psd_array.shape[1], dtype=float)

    print(f"  时间窗口 [{t_min if t_min is not None else '-'}, "
          f"{t_max if t_max is not None else '-'}] s 内共 {n_sel}/{n_time} 个时间点")
    return np.sum(psd_array[mask], axis=0)


def main():
    parser = argparse.ArgumentParser(description='累加注入信号：向 frequencies 投影并叠加')
    parser.add_argument('--list', default=LIST_FILE, help=f'文件列表 (默认: {LIST_FILE})')
    parser.add_argument('--outdir', default=None,
                        help='输出目录 (默认: 本脚本所在目录下的 projections/)')
    parser.add_argument('--t_min', type=float, default=None, help='投影时间窗口下限 (s)')
    parser.add_argument('--t_max', type=float, default=None, help='投影时间窗口上限 (s)')
    args = parser.parse_args()

    # ====================== 1. 读入 injection_list 中的文件名 ======================
    npz_files = read_injection_list(args.list)

    if not npz_files:
        print("错误: injection_list.txt 中没有有效文件路径！")
        sys.exit(1)

    # 输出目录
    if args.outdir is None:
        args.outdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'projections')
    os.makedirs(args.outdir, exist_ok=True)
    print(f"输出目录: {args.outdir}\n")

    sum_projection = None   # 所有文件投影的叠加
    frequencies = None

    # ====================== 2. 逐个文件投影并累加 ======================
    n_ok = 0
    for idx, fpath in enumerate(npz_files, 1):
        if not os.path.exists(fpath):
            print(f"  [{idx}/{len(npz_files)}] 警告: 文件不存在，跳过 -> {fpath}")
            continue

        data = np.load(fpath)

        # 3 个 key
        frequencies = data[KEY_FREQUENCIES]
        times       = data[KEY_TIMES]
        psd_array   = data[KEY_PSD]

        # 兼容性：如果 psd_arrays 形状为 [频率 × 时间]，转置为 [时间 × 频率]
        if psd_array.ndim == 2 and psd_array.shape[0] > psd_array.shape[1]:
            psd_array = psd_array.T

        basename = os.path.basename(fpath).replace('.npz', '')
        print(f"  [{idx}/{len(npz_files)}] {basename}")
        print(f"      {KEY_FREQUENCIES}: {frequencies.shape}, "
              f"{frequencies.min()/1e6:.4f} ~ {frequencies.max()/1e6:.4f} MHz")
        print(f"      {KEY_TIMES}      : {times.shape}, "
              f"{times.min():.4f} ~ {times.max():.4f} s")
        print(f"      {KEY_PSD}        : {psd_array.shape}  [时间 × 频率]")

        # ====================== 3. 向 frequencies 投影 ======================
        projection = project_to_frequencies(psd_array, times, args.t_min, args.t_max)

        # ====================== 4. 叠加到总投影 ======================
        if sum_projection is None:
            sum_projection = projection.copy()
        else:
            if sum_projection.shape != projection.shape:
                print(f"  警告: 投影长度不一致 {sum_projection.shape} vs {projection.shape}，跳过累加该文件")
                continue
            sum_projection += projection

        n_ok += 1
        data.close()

    if sum_projection is None:
        print("错误: 没有任何有效的 npz 文件被读取！")
        sys.exit(1)

    # ====================== 5. 保存叠加后的总二维 npz 文件 ======================
    sum_path = os.path.join(args.outdir, "sum_projection.npz")
    np.savez(sum_path,
             frequencies=np.asarray(frequencies),
             sum_projection=np.asarray(sum_projection))
    print(f"  ✓ 已保存: {sum_path}")

    # ====================== 输出结果 ======================
    print("\n" + "=" * 70)
    print("处理完成:")
    print(f"  成功投影文件数 : {n_ok}/{len(npz_files)}")
    print(f"  frequencies    : {np.asarray(frequencies).shape}")
    print(f"  sum_projection : {sum_projection.shape}")
    print(f"  输出文件       : {sum_path}")
    print("=" * 70)


if __name__ == "__main__":
    main()
