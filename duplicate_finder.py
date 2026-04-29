#!/usr/bin/env python3
"""
重复文件查找工具
扫描指定目录，找出内容完全相同的文件，支持多种哈希算法
"""

import argparse
import hashlib
import os
import csv
import sys
from collections import defaultdict

# 尝试导入xxhash，如果不可用则使用备用方案
try:
    import xxhash
    XXHASH_AVAILABLE = True
except ImportError:
    XXHASH_AVAILABLE = False


def parse_arguments():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description='重复文件查找工具 - 找出内容完全相同的文件',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  python duplicate_finder.py -d /path/to/scan -s 100KB -a md5
  python duplicate_finder.py --dir /home/user --min-size 1MB --algorithm sha1 --output duplicates.csv
        '''
    )
    
    parser.add_argument(
        '-d', '--dir', '--directory',
        required=True,
        help='扫描根目录'
    )
    
    parser.add_argument(
        '-s', '--min-size',
        default='0',
        help='最小文件大小（默认：0，支持单位：B, KB, MB, GB, TB）'
    )
    
    parser.add_argument(
        '-a', '--algorithm',
        choices=['md5', 'sha1', 'sha256', 'sha512', 'xxhash'],
        default='md5',
        help='比对算法（默认：md5，可选：md5, sha1, sha256, sha512, xxhash）'
    )
    
    parser.add_argument(
        '-o', '--output',
        help='输出CSV文件路径（可选）'
    )
    
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='显示详细信息'
    )
    
    return parser.parse_args()


def parse_size(size_str):
    """
    解析文件大小字符串为字节数
    支持单位：B, KB, MB, GB, TB (不区分大小写)
    """
    size_str = size_str.strip().upper()
    units = {
        'B': 1,
        'KB': 1024,
        'MB': 1024 * 1024,
        'GB': 1024 * 1024 * 1024,
        'TB': 1024 * 1024 * 1024 * 1024
    }
    
    for unit, multiplier in units.items():
        if size_str.endswith(unit):
            try:
                size = float(size_str[:-len(unit)])
                return int(size * multiplier)
            except ValueError:
                pass
    
    # 没有单位，默认是字节
    try:
        return int(float(size_str))
    except ValueError:
        raise ValueError(f"无效的文件大小格式: {size_str}")


def scan_files(directory, min_size=0):
    """
    扫描目录中的所有文件，按大小分组
    返回字典: {文件大小: [文件路径列表]}
    """
    size_groups = defaultdict(list)
    file_count = 0
    error_count = 0
    
    print(f"正在扫描目录: {directory}")
    print(f"最小文件大小: {min_size} 字节")
    print("-" * 50)
    
    for root, dirs, files in os.walk(directory):
        for filename in files:
            file_path = os.path.join(root, filename)
            try:
                # 跳过符号链接
                if os.path.islink(file_path):
                    continue
                
                file_size = os.path.getsize(file_path)
                if file_size >= min_size:
                    size_groups[file_size].append(file_path)
                    file_count += 1
            except (OSError, PermissionError) as e:
                error_count += 1
                if error_count <= 10:  # 只显示前10个错误
                    print(f"警告: 无法访问文件 {file_path}: {e}")
                continue
    
    print(f"扫描完成: 发现 {file_count} 个文件")
    if error_count > 0:
        print(f"跳过了 {error_count} 个无法访问的文件")
    
    # 过滤掉只有单个文件的组（不需要比较）
    filtered_groups = {size: paths for size, paths in size_groups.items() if len(paths) > 1}
    print(f"需要进一步比较的组: {len(filtered_groups)} 个（这些组内文件大小相同）")
    
    return filtered_groups


def calculate_hash(file_path, algorithm='md5', block_size=65536):
    """
    计算文件的哈希值
    """
    try:
        if algorithm == 'xxhash':
            if not XXHASH_AVAILABLE:
                raise ImportError("xxhash模块未安装，请使用其他算法或安装xxhash: pip install xxhash")
            hasher = xxhash.xxh3_128()
        elif algorithm == 'sha1':
            hasher = hashlib.sha1()
        elif algorithm == 'sha256':
            hasher = hashlib.sha256()
        elif algorithm == 'sha512':
            hasher = hashlib.sha512()
        else:  # 默认md5
            hasher = hashlib.md5()
        
        with open(file_path, 'rb') as f:
            while True:
                data = f.read(block_size)
                if not data:
                    break
                hasher.update(data)
        
        return hasher.hexdigest()
    except (OSError, PermissionError) as e:
        print(f"警告: 无法读取文件 {file_path}: {e}")
        return None


def find_duplicates_by_hash(size_groups, algorithm='md5', verbose=False):
    """
    对大小相同的文件组，按哈希值找出真正的重复文件
    返回字典: {哈希值: [文件路径列表]}，只包含有重复的组
    """
    total_files = sum(len(paths) for paths in size_groups.values())
    print(f"\n开始计算哈希值，使用算法: {algorithm}")
    print(f"需要处理的文件: {total_files} 个")
    print("-" * 50)
    
    duplicate_groups = {}
    processed = 0
    
    for size, paths in size_groups.items():
        # 对每个大小组，计算哈希值
        hash_groups = defaultdict(list)
        
        for file_path in paths:
            file_hash = calculate_hash(file_path, algorithm)
            if file_hash:
                hash_groups[file_hash].append(file_path)
            
            processed += 1
            if verbose and processed % 10 == 0:
                print(f"进度: {processed}/{total_files} 文件")
        
        # 找出有重复的哈希组
        for file_hash, duplicate_paths in hash_groups.items():
            if len(duplicate_paths) > 1:
                # 使用 (哈希值, 文件大小) 作为键，避免不同大小但相同哈希的冲突（虽然概率极低）
                key = (file_hash, size)
                duplicate_groups[key] = duplicate_paths
    
    return duplicate_groups


def format_size(size_bytes):
    """
    将字节数格式化为可读的字符串
    """
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} PB"


def display_results(duplicate_groups):
    """
    显示重复文件分组结果
    """
    if not duplicate_groups:
        print("\n" + "=" * 50)
        print("未找到重复文件")
        print("=" * 50)
        return
    
    total_duplicate_files = sum(len(paths) for paths in duplicate_groups.values())
    total_groups = len(duplicate_groups)
    total_wasted_space = sum(
        size * (len(paths) - 1)  # 减去一份原始文件
        for (hash_val, size), paths in duplicate_groups.items()
    )
    
    print("\n" + "=" * 70)
    print(f"找到 {total_groups} 组重复文件，共 {total_duplicate_files} 个文件")
    print(f"可释放空间: {format_size(total_wasted_space)}")
    print("=" * 70)
    
    for idx, ((file_hash, file_size), paths) in enumerate(duplicate_groups.items(), 1):
        print(f"\n【第 {idx} 组】")
        print(f"  文件大小: {format_size(file_size)} ({file_size} 字节)")
        print(f"  哈希值: {file_hash}")
        print(f"  包含文件 ({len(paths)} 个):")
        for i, path in enumerate(paths, 1):
            print(f"    {i}. {path}")
    
    print("\n" + "=" * 70)
    print("注意: 本工具仅报告重复文件，不会自动删除任何文件")
    print("=" * 70)


def export_to_csv(duplicate_groups, output_path):
    """
    将结果导出为CSV文件
    CSV格式: 组ID, 文件大小, 哈希值, 文件路径
    """
    try:
        with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            # 写入表头
            writer.writerow(['GroupID', 'FileSizeBytes', 'FileSizeReadable', 'Hash', 'FilePath'])
            
            for group_id, ((file_hash, file_size), paths) in enumerate(duplicate_groups.items(), 1):
                for path in paths:
                    writer.writerow([
                        group_id,
                        file_size,
                        format_size(file_size),
                        file_hash,
                        path
                    ])
        
        print(f"\n结果已导出到: {output_path}")
        return True
    except Exception as e:
        print(f"错误: 无法导出CSV文件: {e}")
        return False


def main():
    """主函数"""
    args = parse_arguments()
    
    # 解析最小文件大小
    try:
        min_size = parse_size(args.min_size)
    except ValueError as e:
        print(f"错误: {e}")
        sys.exit(1)
    
    # 检查目录是否存在
    if not os.path.isdir(args.dir):
        print(f"错误: 目录不存在: {args.dir}")
        sys.exit(1)
    
    # 检查xxhash是否可用
    if args.algorithm == 'xxhash' and not XXHASH_AVAILABLE:
        print("错误: xxhash模块未安装")
        print("请选择其他算法（md5, sha1, sha256, sha512）或安装xxhash:")
        print("  pip install xxhash")
        sys.exit(1)
    
    print("=" * 70)
    print("重复文件查找工具")
    print("=" * 70)
    print(f"扫描目录: {args.dir}")
    print(f"最小文件大小: {args.min_size} ({min_size} 字节)")
    print(f"比对算法: {args.algorithm}")
    if args.output:
        print(f"CSV输出: {args.output}")
    print("=" * 70)
    
    # 步骤1: 扫描文件并按大小分组
    size_groups = scan_files(args.dir, min_size)
    
    if not size_groups:
        print("\n没有找到需要比较的文件（没有大小相同的文件）")
        print("程序结束")
        sys.exit(0)
    
    # 步骤2: 按哈希值找出真正的重复文件
    duplicate_groups = find_duplicates_by_hash(size_groups, args.algorithm, args.verbose)
    
    # 步骤3: 显示结果
    display_results(duplicate_groups)
    
    # 步骤4: 导出CSV（如果指定）
    if args.output and duplicate_groups:
        export_to_csv(duplicate_groups, args.output)
    
    # 统计信息
    if duplicate_groups:
        total_groups = len(duplicate_groups)
        total_files = sum(len(paths) for paths in duplicate_groups.values())
        print(f"\n统计: 共找到 {total_groups} 组重复文件，{total_files} 个文件")
    else:
        print("\n未发现重复文件")


if __name__ == '__main__':
    main()
