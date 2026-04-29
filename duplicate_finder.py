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
  python duplicate_finder.py -d /path/to/scan --block-size 128KB -v
  python duplicate_finder.py -d /path/to/scan --follow-symlinks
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
        '-b', '--block-size',
        default='64KB',
        help='哈希计算块大小（默认：64KB，支持单位：B, KB, MB）'
    )
    
    parser.add_argument(
        '-o', '--output',
        help='输出CSV文件路径（可选）'
    )
    
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='显示详细信息（包括正在处理的文件路径）'
    )
    
    parser.add_argument(
        '--follow-symlinks',
        action='store_true',
        help='跟随目录符号链接（默认：不跟随，避免循环）'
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


def scan_files(directory, min_size=0, verbose=False, follow_symlinks=False):
    """
    扫描目录中的所有文件，按大小分组
    返回字典: {文件大小: [文件路径列表]}
    同时返回统计信息和错误列表
    """
    size_groups = defaultdict(list)
    total_files_scanned = 0
    files_too_small = 0
    file_symlinks_skipped = 0
    dir_symlinks_skipped = []  # 存储被跳过的目录符号链接路径
    errors = []
    
    # 用于检测目录符号链接循环
    visited_dirs = set()
    
    print(f"正在扫描目录: {directory}")
    print(f"最小文件大小: {min_size} 字节")
    print(f"跟随目录符号链接: {'是' if follow_symlinks else '否'}")
    print("-" * 50)
    
    for root, dirs, files in os.walk(directory, followlinks=False):
        # 处理目录符号链接
        dirs_to_remove = []
        for dir_name in dirs:
            dir_path = os.path.join(root, dir_name)
            if os.path.islink(dir_path):
                # 获取真实路径进行循环检测
                try:
                    real_path = os.path.realpath(dir_path)
                    
                    if follow_symlinks:
                        # 用户选择跟随符号链接，检查是否会导致循环
                        if real_path in visited_dirs:
                            errors.append(f"检测到目录符号链接循环，跳过: {dir_path} -> {real_path}")
                            dir_symlinks_skipped.append(dir_path)
                            dirs_to_remove.append(dir_name)
                        else:
                            # 允许跟随，但记录真实路径
                            if verbose:
                                print(f"跟随目录符号链接: {dir_path} -> {real_path}")
                    else:
                        # 不跟随目录符号链接
                        dir_symlinks_skipped.append(dir_path)
                        if verbose:
                            print(f"跳过目录符号链接: {dir_path}")
                        dirs_to_remove.append(dir_name)
                        
                except OSError as e:
                    errors.append(f"无法解析符号链接 {dir_path}: {e}")
                    dirs_to_remove.append(dir_name)
        
        # 从dirs列表中移除要跳过的目录
        for d in dirs_to_remove:
            dirs.remove(d)
        
        # 记录已访问的真实目录路径
        try:
            real_root = os.path.realpath(root)
            visited_dirs.add(real_root)
        except OSError:
            pass
        
        # 处理文件
        for filename in files:
            file_path = os.path.join(root, filename)
            total_files_scanned += 1
            
            try:
                # 跳过符号链接文件
                if os.path.islink(file_path):
                    file_symlinks_skipped += 1
                    if verbose:
                        print(f"跳过符号链接文件: {file_path}")
                    continue
                
                file_size = os.path.getsize(file_path)
                
                if file_size >= min_size:
                    size_groups[file_size].append(file_path)
                    if verbose:
                        print(f"扫描文件: {file_path} ({file_size} 字节)")
                else:
                    files_too_small += 1
                    if verbose:
                        print(f"文件太小，跳过: {file_path} ({file_size} 字节 < {min_size} 字节)")
                        
            except (OSError, PermissionError) as e:
                errors.append(f"无法访问文件 {file_path}: {e}")
                continue
    
    # 显示被跳过的目录符号链接（非详细模式也显示）
    if dir_symlinks_skipped:
        print("\n" + "-" * 50)
        print(f"跳过的目录符号链接 ({len(dir_symlinks_skipped)} 个):")
        for i, dir_path in enumerate(sorted(dir_symlinks_skipped), 1):
            print(f"  {i}. {dir_path}")
        print("-" * 50)
    
    print(f"\n扫描完成统计:")
    print(f"  总计扫描文件: {total_files_scanned} 个")
    print(f"  符合条件的文件: {sum(len(paths) for paths in size_groups.values())} 个")
    print(f"  因太小被跳过: {files_too_small} 个")
    print(f"  文件符号链接被跳过: {file_symlinks_skipped} 个")
    print(f"  目录符号链接被跳过: {len(dir_symlinks_skipped)} 个")
    print(f"  访问错误: {len(errors)} 个")
    
    # 显示所有错误
    if errors:
        print("\n" + "=" * 70)
        print("错误列表:")
        print("-" * 70)
        for i, error in enumerate(errors, 1):
            print(f"  {i}. {error}")
        print("=" * 70)
    
    # 过滤掉只有单个文件的组（不需要比较）
    filtered_groups = {size: paths for size, paths in size_groups.items() if len(paths) > 1}
    print(f"\n需要进一步比较的组: {len(filtered_groups)} 个（这些组内文件大小相同）")
    
    # 返回分组和统计信息
    stats = {
        'total_scanned': total_files_scanned,
        'too_small': files_too_small,
        'file_symlink_skipped': file_symlinks_skipped,
        'dir_symlink_skipped': len(dir_symlinks_skipped),
        'dir_symlink_list': dir_symlinks_skipped,
        'errors': len(errors),
        'error_list': errors
    }
    
    return filtered_groups, stats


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
        raise  # 重新抛出，让调用者处理
    except Exception as e:
        raise RuntimeError(f"计算哈希失败 {file_path}: {e}")


def find_duplicates_by_hash(size_groups, algorithm='md5', block_size=65536, verbose=False):
    """
    对大小相同的文件组，按哈希值找出真正的重复文件
    返回字典: {哈希值: [文件路径列表]}，只包含有重复的组
    组内文件路径按字母顺序排序
    """
    total_files = sum(len(paths) for paths in size_groups.values())
    print(f"\n开始计算哈希值，使用算法: {algorithm}")
    print(f"块大小: {block_size} 字节")
    print(f"需要处理的文件: {total_files} 个")
    print("-" * 50)
    
    duplicate_groups = {}
    processed = 0
    hash_errors = []
    
    for size in sorted(size_groups.keys()):  # 按大小顺序处理
        paths = size_groups[size]
        # 对每个大小组的文件路径先排序，确保处理顺序一致
        sorted_paths = sorted(paths)
        
        # 对每个大小组，计算哈希值
        hash_groups = defaultdict(list)
        
        for file_path in sorted_paths:
            processed += 1
            
            if verbose:
                print(f"[{processed}/{total_files}] 计算哈希: {file_path}")
            
            try:
                file_hash = calculate_hash(file_path, algorithm, block_size)
                if file_hash:
                    hash_groups[file_hash].append(file_path)
            except Exception as e:
                # 哈希错误信息中包含文件大小
                hash_errors.append(f"无法计算哈希 ({format_size(size)}) {file_path}: {e}")
                continue
        
        # 找出有重复的哈希组
        for file_hash, duplicate_paths in hash_groups.items():
            if len(duplicate_paths) > 1:
                # 对组内文件路径进行排序，确保输出顺序固定
                sorted_duplicate_paths = sorted(duplicate_paths)
                # 使用 (哈希值, 文件大小) 作为键，避免不同大小但相同哈希的冲突（虽然概率极低）
                key = (file_hash, size)
                duplicate_groups[key] = sorted_duplicate_paths
    
    # 显示哈希计算错误
    if hash_errors:
        print("\n" + "=" * 70)
        print("哈希计算错误列表:")
        print("-" * 70)
        for i, error in enumerate(hash_errors, 1):
            print(f"  {i}. {error}")
        print("=" * 70)
    
    return duplicate_groups, hash_errors


def format_size(size_bytes):
    """
    将字节数格式化为可读的字符串
    """
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} PB"


def display_results(duplicate_groups, scan_stats, hash_errors):
    """
    显示重复文件分组结果
    重复组按文件大小降序、哈希值升序排序，确保输出顺序固定
    """
    if not duplicate_groups:
        print("\n" + "=" * 70)
        print("未找到重复文件")
        print("=" * 70)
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
    
    # 对重复组进行排序：按文件大小降序，再按哈希值升序
    # 这样大的重复文件会先显示，方便用户优先清理
    sorted_keys = sorted(
        duplicate_groups.keys(),
        key=lambda x: (-x[1], x[0])  # -x[1] 是大小降序，x[0] 是哈希值升序
    )
    
    for idx, key in enumerate(sorted_keys, 1):
        file_hash, file_size = key
        paths = duplicate_groups[key]
        
        print(f"\n【第 {idx} 组】")
        print(f"  文件大小: {format_size(file_size)} ({file_size} 字节)")
        print(f"  哈希值: {file_hash}")
        print(f"  包含文件 ({len(paths)} 个):")
        # 路径已经在 find_duplicates_by_hash 中排过序了
        for i, path in enumerate(paths, 1):
            print(f"    {i}. {path}")
    
    print("\n" + "=" * 70)
    print("注意: 本工具仅报告重复文件，不会自动删除任何文件")
    print("=" * 70)


def export_to_csv(duplicate_groups, output_path):
    """
    将结果导出为CSV文件
    CSV格式: 组ID, 文件大小, 哈希值, 文件路径
    组内文件路径已排序
    """
    try:
        # 对重复组进行排序（与display_results相同的排序规则）
        sorted_keys = sorted(
            duplicate_groups.keys(),
            key=lambda x: (-x[1], x[0])
        )
        
        with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            # 写入表头
            writer.writerow(['GroupID', 'FileSizeBytes', 'FileSizeReadable', 'Hash', 'FilePath'])
            
            for group_id, key in enumerate(sorted_keys, 1):
                file_hash, file_size = key
                paths = duplicate_groups[key]
                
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
    
    # 解析块大小
    try:
        block_size = parse_size(args.block_size)
        if block_size <= 0:
            raise ValueError("块大小必须大于0")
    except ValueError as e:
        print(f"错误: 块大小无效: {e}")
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
    print(f"哈希块大小: {args.block_size} ({block_size} 字节)")
    print(f"跟随目录符号链接: {'是' if args.follow_symlinks else '否'}")
    if args.output:
        print(f"CSV输出: {args.output}")
    if args.verbose:
        print(f"详细模式: 开启")
    print("=" * 70)
    
    # 步骤1: 扫描文件并按大小分组
    size_groups, scan_stats = scan_files(
        args.dir, 
        min_size, 
        args.verbose,
        args.follow_symlinks
    )
    
    if not size_groups:
        print("\n没有找到需要比较的文件（没有大小相同的文件）")
        print("程序结束")
        sys.exit(0)
    
    # 步骤2: 按哈希值找出真正的重复文件
    duplicate_groups, hash_errors = find_duplicates_by_hash(
        size_groups, 
        args.algorithm, 
        block_size, 
        args.verbose
    )
    
    # 步骤3: 显示结果
    display_results(duplicate_groups, scan_stats, hash_errors)
    
    # 步骤4: 导出CSV（如果指定）
    if args.output and duplicate_groups:
        export_to_csv(duplicate_groups, args.output)
    
    # 最终统计信息
    print("\n" + "=" * 70)
    print("最终统计:")
    print("-" * 70)
    print(f"  扫描文件总数: {scan_stats['total_scanned']}")
    print(f"  因太小被跳过: {scan_stats['too_small']}")
    print(f"  文件符号链接被跳过: {scan_stats['file_symlink_skipped']}")
    print(f"  目录符号链接被跳过: {scan_stats['dir_symlink_skipped']}")
    print(f"  访问错误: {scan_stats['errors']}")
    print(f"  哈希计算错误: {len(hash_errors)}")
    
    if duplicate_groups:
        total_groups = len(duplicate_groups)
        total_files = sum(len(paths) for paths in duplicate_groups.values())
        total_wasted = sum(
            size * (len(paths) - 1)
            for (hash_val, size), paths in duplicate_groups.items()
        )
        print(f"  重复文件组数: {total_groups}")
        print(f"  重复文件总数: {total_files}")
        print(f"  可释放空间: {format_size(total_wasted)}")
    else:
        print(f"  重复文件组数: 0")
        print(f"  重复文件总数: 0")
    
    print("=" * 70)


if __name__ == '__main__':
    main()
