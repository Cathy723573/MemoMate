#!/usr/bin/env python3
"""
强制同步所有狼人杀相关记录
"""
import sqlite3
from datetime import datetime

def force_sync_wolfkill():
    """强制同步狼人杀记录"""
    try:
        conn = sqlite3.connect('memomate.db')
        cursor = conn.cursor()
        
        print("🎮 强制检查和同步所有狼人杀记录...")
        
        # 更广泛的搜索
        search_terms = ['%狼人%', '%晚上8点%', '%周五晚上8点%']
        all_records = []
        
        for term in search_terms:
            cursor.execute('''
                SELECT id, content, category, is_completed, due_date, due_time, created_at
                FROM content 
                WHERE content LIKE ? 
                AND (is_deleted IS NULL OR is_deleted = 0)
                ORDER BY created_at DESC
            ''', (term,))
            
            records = cursor.fetchall()
            for record in records:
                if record not in all_records:
                    all_records.append(record)
        
        print(f"找到 {len(all_records)} 条相关记录:")
        
        wolfkill_records = []
        for record in all_records:
            id, content, category, is_completed, due_date, due_time, created_at = record
            status = "✅ 已完成" if is_completed else "❌ 未完成"
            print(f"  ID {id} ({category}): {content} - {status} - {due_date} {due_time}")
            
            # 专门找"周五晚上8点狼人杀"的记录
            if "狼人" in content and "周五" in content and "晚上8点" in content:
                wolfkill_records.append(record)
        
        print(f"\n🎯 狼人杀专门记录 ({len(wolfkill_records)} 条):")
        for record in wolfkill_records:
            id, content, category, is_completed, due_date, due_time, created_at = record
            status = "✅ 已完成" if is_completed else "❌ 未完成"
            print(f"  ID {id} ({category}): {status}")
        
        if len(wolfkill_records) > 1:
            # 检查是否有不同的完成状态
            completions = [r[3] for r in wolfkill_records]
            unique_completions = set(completions)
            
            if len(unique_completions) > 1:
                print(f"\n🔄 发现不同步状态，需要修复...")
                
                # 优先使用已完成状态
                target_status = 1 if 1 in completions else 0
                status_text = "已完成" if target_status else "未完成"
                print(f"   统一设置为: {status_text}")
                
                # 更新所有相关记录
                current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                for record in wolfkill_records:
                    record_id = record[0]
                    cursor.execute('''
                        UPDATE content 
                        SET is_completed = ?, updated_at = ?
                        WHERE id = ?
                    ''', (target_status, current_time, record_id))
                    print(f"      ✅ 更新 ID {record_id}")
                
                conn.commit()
                print(f"\n🎉 已强制同步 {len(wolfkill_records)} 条狼人杀记录!")
            else:
                print(f"\n✅ 所有狼人杀记录状态已同步: {'已完成' if completions[0] else '未完成'}")
        
        # 如果没有找到多条记录，检查是否有其他相似内容的记录
        if len(wolfkill_records) <= 1:
            print(f"\n🔍 查找所有相同日期时间的记录...")
            cursor.execute('''
                SELECT id, content, category, is_completed, due_date, due_time
                FROM content 
                WHERE due_date = '2025-08-22' AND due_time = '20:00'
                AND (is_deleted IS NULL OR is_deleted = 0)
                ORDER BY category, id
            ''')
            
            date_records = cursor.fetchall()
            print(f"相同日期时间的记录 ({len(date_records)} 条):")
            for record in date_records:
                id, content, category, is_completed, due_date, due_time = record
                status = "✅ 已完成" if is_completed else "❌ 未完成"
                print(f"  ID {id} ({category}): {content[:30]}... - {status}")
        
        conn.close()
        
        print(f"\n💡 修复完成后，请:")
        print(f"   1. 硬刷新浏览器 (Ctrl+F5)")
        print(f"   2. 检查日历中8月22日的事项")
        print(f"   3. 确认已完成事项显示为浅绿色且有划线")
        
        return True
        
    except Exception as e:
        print(f"❌ 强制同步出错: {e}")
        return False

if __name__ == "__main__":
    force_sync_wolfkill()
