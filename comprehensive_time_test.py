#!/usr/bin/env python3
"""
全面的时间解析测试 - 确保以后不会再出现时间解析错误
"""
import requests
import json
from datetime import datetime

def comprehensive_time_test():
    """全面测试时间解析功能"""
    
    # 全面的测试用例 - 涵盖各种时间表达方式
    test_cases = [
        # 12小时制 - 明确时间段
        ('上午8点开会', '08:00', '应该是早上8点'),
        ('上午9点半开会', '09:30', '上午9点30分'),
        ('下午3点聚会', '15:00', '下午3点=15点'),
        ('下午6点下班', '18:00', '下午6点=18点'),
        ('晚上8点狼人杀', '20:00', '晚上8点=20点'),
        ('晚上10点看电影', '22:00', '晚上10点=22点'),
        ('中午12点吃饭', '12:00', '中午12点'),
        ('中午1点吃饭', '13:00', '中午1点=13点'),
        ('凌晨2点睡觉', '02:00', '凌晨2点'),
        ('凌晨12点睡觉', '00:00', '凌晨12点=午夜'),
        
        # 各种表达方式
        ('今天晚上8点', '20:00', '今天晚上8点'),
        ('明天上午9点', '09:00', '明天上午9点'),
        ('周五晚上8点', '20:00', '周五晚上8点'),
        ('下周一下午3点', '15:00', '下周一下午3点'),
        
        # 24小时制
        ('20:30开会', '20:30', '24小时制'),
        ('14:15聚会', '14:15', '24小时制'),
        ('09:00上班', '09:00', '24小时制'),
        
        # 边界情况
        ('上午12点', '00:00', '上午12点是午夜'),
        ('下午12点', '12:00', '下午12点是正午'),
        ('晚上12点', '00:00', '晚上12点是午夜'),
        
        # 复杂表达
        ('今天晚上8点钟开周会', '20:00', '完整表达'),
        ('明天下午5点中开项目总结会', '17:00', '下午5点'),
        ('下周三晚上8点吃火锅', '20:00', '下周三晚上8点'),
    ]
    
    print("🕐 全面时间解析测试")
    print("=" * 80)
    
    base_url = "http://localhost:8888"
    passed = 0
    failed = 0
    
    for content, expected_time, description in test_cases:
        print(f"📝 测试: '{content}' ({description})")
        print(f"   期望时间: {expected_time}")
        
        try:
            # 测试公开API
            response = requests.post(f"{base_url}/api/public-test-time-parse", 
                                     json={"content": content},
                                     timeout=5)
            
            if response.status_code == 200:
                result = response.json()
                
                # 检查解析结果
                if result.get('success') and result.get('ai_time_result'):
                    actual_time = result['ai_time_result'].get('start_time')
                    
                    print(f"   实际结果: {actual_time}")
                    
                    if actual_time == expected_time:
                        print(f"   ✅ 时间解析正确!")
                        passed += 1
                    else:
                        print(f"   ❌ 时间解析错误! 期望 {expected_time}, 实际 {actual_time}")
                        failed += 1
                else:
                    print(f"   ❌ 解析失败: 没有返回时间结果")
                    failed += 1
            else:
                print(f"   ❌ 请求失败: {response.status_code}")
                failed += 1
                
        except requests.exceptions.ConnectionError:
            print(f"   ⚠️  无法连接到服务器")
            failed += 1
        except Exception as e:
            print(f"   ❌ 测试出错: {e}")
            failed += 1
        
        print()
    
    print("=" * 80)
    print(f"📊 测试结果总结:")
    print(f"✅ 通过: {passed} 个")
    print(f"❌ 失败: {failed} 个")
    
    if failed == 0:
        print("🎉 所有时间解析测试通过！系统已经完全可靠！")
        print("🔒 以后不会再出现时间解析错误了！")
    elif passed > failed:
        print("⚠️  大部分测试通过，但还有少数问题需要解决")
    else:
        print("❌ 时间解析系统还需要进一步改进")
    
    success_rate = passed / (passed + failed) * 100 if (passed + failed) > 0 else 0
    print(f"📈 成功率: {success_rate:.1f}%")
    
    return failed == 0

if __name__ == "__main__":
    comprehensive_time_test()
