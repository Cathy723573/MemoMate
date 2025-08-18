#!/usr/bin/env python3
"""
专门修复狼人杀记录的同步问题
"""
import sqlite3
from datetime import datetime

def fix_wolfkill_sync():
    """专门修复狼人杀记录"""
    try:
        conn = sqlite3.connect('memomate.db')
        cursor = conn.cursor()
        
        print("🎮 专门修复狼人杀记录同步...")
        
        # 查找所有狼人杀相关记录
        cursor.execute('''
            SELECT id, content, category, is_completed, due_date, due_time
            FROM content 
            WHERE content LIKE '%狼人%' 
            AND (is_deleted IS NULL OR is_deleted = 0)
            ORDER BY due_date, due_time, category
        ''')
        
        records = cursor.fetchall()
        
        print(f"找到 {len(records)} 条狼人杀记录:")
        for record in records:
            id, content, category, is_completed, due_date, due_time = record
            status = "✅ 已完成" if is_completed else "❌ 未完成"
            print(f"  ID {id} ({category}): {content} - {status} - {due_date} {due_time}")
        
        if len(records) > 0:
            # 按内容和日期时间分组
            groups = {}
            for record in records:
                id, content, category, is_completed, due_date, due_time = record
                key = f"{content}|{due_date}|{due_time}"
                if key not in groups:
                    groups[key] = []
                groups[key].append(record)
            
            print(f"\n🔄 按内容和时间分组，找到 {len(groups)} 个组:")
            
            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            total_fixed = 0
            
            for key, group_records in groups.items():
                content_info = key.split('|')
                content_text = content_info[0]
                due_date = content_info[1]
                due_time = content_info[2]
                
                print(f"\n📋 处理组: {content_text} ({due_date} {due_time})")
                
                # 检查组内是否有不同的完成状态
                completions = [r[3] for r in group_records]
                unique_completions = set(completions)
                
                if len(unique_completions) > 1:
                    print(f"   发现不同步的完成状态: {completions}")
                    # 优先使用已完成状态
                    target_status = 1 if 1 in completions else 0
                    status_text = "已完成" if target_status else "未完成"
                    print(f"   🎯 统一为: {status_text}")
                    
                    # 更新组内所有记录
                    for record in group_records:
                        record_id = record[0]
                        cursor.execute('''
                            UPDATE content 
                            SET is_completed = ?, updated_at = ?
                            WHERE id = ?
                        ''', (target_status, current_time, record_id))
                        print(f"      更新 ID {record_id}: {record[2]} -> {status_text}")
                    
                    total_fixed += len(group_records)
                else:
                    print(f"   ✅ 该组状态已同步: {'已完成' if completions[0] else '未完成'}")
        
        conn.commit()
        conn.close()
        
        print(f"\n🎉 狼人杀记录同步完成！")
        print(f"   修复记录数: {total_fixed}")
        
        if total_fixed > 0:
            print(f"\n💡 现在请:")
            print(f"   1. 硬刷新浏览器页面 (Ctrl+F5)")
            print(f"   2. 查看日历中的狼人杀事项是否变为浅绿色并划掉")
            print(f"   3. 测试在待办事项中切换完成状态，看日历是否同步")
        
        return True
        
    except Exception as e:
        print(f"❌ 修复过程出错: {e}")
        return False

if __name__ == "__main__":
    fix_wolfkill_sync()
