#!/usr/bin/env python3
"""
修复数据库中现有的待办事项和日历事项完成状态不同步问题
"""
import sqlite3
from datetime import datetime

def fix_existing_sync():
    """修复现有的同步问题"""
    try:
        conn = sqlite3.connect('memomate.db')
        cursor = conn.cursor()
        
        print("🔍 查找不同步的记录...")
        
        # 查找所有有相同内容、日期、时间但完成状态不同的记录组
        cursor.execute('''
            SELECT content, due_date, due_time, 
                   GROUP_CONCAT(id) as ids,
                   GROUP_CONCAT(category) as categories,
                   GROUP_CONCAT(is_completed) as completions,
                   COUNT(*) as count
            FROM content 
            WHERE (is_deleted IS NULL OR is_deleted = 0)
            AND content IS NOT NULL
            AND (due_date IS NOT NULL OR due_time IS NOT NULL)
            GROUP BY content, due_date, due_time
            HAVING COUNT(*) > 1
        ''')
        
        groups = cursor.fetchall()
        fixed_count = 0
        
        print(f"发现 {len(groups)} 个可能需要同步的记录组")
        
        for group in groups:
            content, due_date, due_time, ids_str, categories_str, completions_str, count = group
            
            ids = ids_str.split(',') if ids_str else []
            categories = categories_str.split(',') if categories_str else []
            completions = [int(c) for c in completions_str.split(',') if c] if completions_str else []
            
            # 检查是否有不同的完成状态
            unique_completions = set(completions)
            if len(unique_completions) > 1:
                print(f"\n📋 不同步的记录组:")
                print(f"   内容: {content}")
                print(f"   日期时间: {due_date} {due_time}")
                print(f"   记录IDs: {ids}")
                print(f"   分类: {categories}")
                print(f"   完成状态: {completions}")
                
                # 确定应该使用的完成状态（优先使用已完成状态）
                target_completion = 1 if 1 in completions else 0
                completion_text = "已完成" if target_completion else "未完成"
                
                print(f"   🎯 统一为: {completion_text}")
                
                # 更新所有相关记录为统一状态
                current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                
                for record_id in ids:
                    cursor.execute('''
                        UPDATE content 
                        SET is_completed = ?, updated_at = ?
                        WHERE id = ?
                    ''', (target_completion, current_time, record_id))
                
                fixed_count += len(ids)
                print(f"   ✅ 已更新 {len(ids)} 条记录")
        
        # 特别处理狼人杀的记录
        print(f"\n🎮 特别检查狼人杀记录...")
        cursor.execute('''
            SELECT id, category, is_completed, content, due_date, due_time
            FROM content 
            WHERE content LIKE '%狼人%' AND (is_deleted IS NULL OR is_deleted = 0)
            ORDER BY due_date, due_time, category
        ''')
        
        wolfkill_records = cursor.fetchall()
        print(f"狼人杀相关记录:")
        for record in wolfkill_records:
            id, category, is_completed, content, due_date, due_time = record
            status = "✅ 已完成" if is_completed else "❌ 未完成"
            print(f"  ID {id} ({category}): {content} - {status}")
        
        if len(wolfkill_records) > 1:
            # 获取最新的完成状态（优先已完成）
            completions = [r[2] for r in wolfkill_records]
            target_status = 1 if 1 in completions else 0
            
            print(f"\n🔄 将所有狼人杀记录同步为: {'已完成' if target_status else '未完成'}")
            
            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            for record in wolfkill_records:
                record_id = record[0]
                cursor.execute('''
                    UPDATE content 
                    SET is_completed = ?, updated_at = ?
                    WHERE id = ?
                ''', (target_status, current_time, record_id))
            
            fixed_count += len(wolfkill_records)
        
        conn.commit()
        conn.close()
        
        print(f"\n🎉 同步修复完成！")
        print(f"   总共修复: {fixed_count} 条记录")
        print(f"   修复组数: {len([g for g in groups if len(set([int(c) for c in g[5].split(',') if c])) > 1])}")
        
        if fixed_count > 0:
            print(f"\n💡 建议现在:")
            print(f"   1. 刷新浏览器页面")
            print(f"   2. 检查待办事项和日历是否同步")
            print(f"   3. 测试完成状态切换功能")
        
        return True
        
    except Exception as e:
        print(f"❌ 修复过程出错: {e}")
        return False

if __name__ == "__main__":
    fix_existing_sync()
