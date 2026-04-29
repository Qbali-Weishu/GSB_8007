#!/usr/bin/env python3
"""创建测试文件用于测试重复文件查找工具"""

import os

test_dir = '/Volumes/Data/PROJECT/GSB/26_4_29/8007/test_dir'
subdir1 = os.path.join(test_dir, 'subdir1')

# 创建目录
os.makedirs(subdir1, exist_ok=True)

# 第一组：完全相同的文件（3份）
content1 = "这是第一组测试文件的内容。\n所有这些文件的内容完全相同。\n用于测试重复文件查找。"

with open(os.path.join(test_dir, 'file_a1.txt'), 'w', encoding='utf-8') as f:
    f.write(content1)

with open(os.path.join(test_dir, 'file_a2.txt'), 'w', encoding='utf-8') as f:
    f.write(content1)

with open(os.path.join(subdir1, 'file_a3.txt'), 'w', encoding='utf-8') as f:
    f.write(content1)

# 内容稍有不同但大小相同的文件（与第一组大小相同）
# 修改最后一个字符：句号改为感叹号
content2 = "这是第一组测试文件的内容。\n所有这些文件的内容完全相同。\n用于测试重复文件查找！"
with open(os.path.join(test_dir, 'file_b1.txt'), 'w', encoding='utf-8') as f:
    f.write(content2)

# 第二组：完全相同的文件（2份）
content3 = "这是第二组测试文件。\n这组只有2个文件，内容也完全相同。\n用于测试多组重复。"
with open(os.path.join(test_dir, 'file_c1.txt'), 'w', encoding='utf-8') as f:
    f.write(content3)

with open(os.path.join(subdir1, 'file_c2.txt'), 'w', encoding='utf-8') as f:
    f.write(content3)

# 完全不同的文件（独立，没有重复）
content4 = "这是一个独立的文件，没有任何重复。\n它的内容是唯一的。"
with open(os.path.join(test_dir, 'file_d1.txt'), 'w', encoding='utf-8') as f:
    f.write(content4)

# 验证文件
print("测试文件创建完成！")
print("-" * 60)

files_info = []
for root, dirs, files in os.walk(test_dir):
    for filename in files:
        filepath = os.path.join(root, filename)
        size = os.path.getsize(filepath)
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        files_info.append((filepath, size, content))

# 按路径排序显示
for filepath, size, content in sorted(files_info):
    print(f"{filepath}")
    print(f"  大小: {size} 字节")
    print(f"  内容: {repr(content)}")
    print()

print("=" * 60)
print("预期测试结果：")
print("1. file_a1.txt, file_a2.txt, file_a3.txt 应该在同一组（内容相同）")
print("2. file_b1.txt 应该独立（与第一组大小相同但内容不同）")
print("3. file_c1.txt, file_c2.txt 应该在同一组（内容相同）")
print("4. file_d1.txt 应该独立（没有重复）")
print("=" * 60)
