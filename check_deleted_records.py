#!/usr/bin/env python3
"""
检查所有狼人杀相关记录，包括被删除的
"""
import sqlite3

def check_all_records():
    """检查所有记录，包括删除的"""
    try:
        conn = sqlite3.connect('memomate.db')
        cursor = conn.cursor()
        
        print("🔍 检查所有狼人杀相关记录（包括已删除）...")
        
        # 查找所有狼人杀记录，不过滤删除状态
        cursor.execute('''
            SELECT id, content, category, is_completed, due_date, due_time, is_deleted, created_at
            FROM content 
            WHERE content LIKE '%狼人%' OR content LIKE '%周五晚上8点%'
            ORDER BY created_at DESC
        ''')
        
        records = cursor.fetchall()
        
        print(f"找到 {len(records)} 条记录:")
        for record in records:
            id, content, category, is_completed, due_date, due_time, is_deleted, created_at = record
            status = "✅ 已完成" if is_completed else "❌ 未完成"
            deleted_status = f"(已删除:{is_deleted})" if is_deleted else ""
            print(f"  ID {id} ({category}): {content} - {status} {deleted_status}")
            print(f"      日期时间: {due_date} {due_time}, 创建: {created_at}")
        
        # 检查回收站中的记录
        print(f"\n🗑️ 检查回收站记录...")
        cursor.execute('''
            SELECT content_id, deleted_at 
            FROM recycle_bin 
            ORDER BY deleted_at DESC 
            LIMIT 10
        ''')
        
        recycle_records = cursor.fetchall()
        print(f"回收站中有 {len(recycle_records)} 条记录")
        
        for record in recycle_records:
            content_id, deleted_at = record
            # 查找对应的内容
            cursor.execute('''
                SELECT content, category 
                FROM content 
                WHERE id = ?
            ''', (content_id,))
            content_info = cursor.fetchone()
            if content_info and "狼人" in content_info[0]:
                print(f"  ID {content_id}: {content_info[0]} ({content_info[1]}) - 删除于 {deleted_at}")
        
        conn.close()
        
        print(f"\n💡 如果日历中仍显示旧的事项，可能是:")
        print(f"   1. 前端缓存问题 - 请硬刷新浏览器 (Ctrl+F5)")
        print(f"   2. 浏览器本地存储缓存 - 请清除浏览器缓存")
        print(f"   3. Flask应用缓存 - 请重启应用")
        
        return True
        
    except Exception as e:
        print(f"❌ 检查过程出错: {e}")
        return False

if __name__ == "__main__":
    check_all_records()
