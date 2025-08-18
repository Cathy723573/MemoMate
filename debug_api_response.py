#!/usr/bin/env python3
"""
调试API响应，看看返回的具体内容
"""
import requests
import json

def debug_api():
    """调试API响应"""
    
    test_content = "晚上8点狼人杀"
    
    print(f"测试内容: {test_content}")
    print("=" * 50)
    
    try:
        base_url = "http://localhost:8888"
        response = requests.post(f"{base_url}/api/public-test-time-parse", 
                                 json={"content": test_content},
                                 timeout=5)
        
        print(f"HTTP状态码: {response.status_code}")
        print(f"响应头: {dict(response.headers)}")
        print("=" * 50)
        
        if response.status_code == 200:
            result = response.json()
            print("完整的JSON响应:")
            print(json.dumps(result, indent=2, ensure_ascii=False))
            print("=" * 50)
            
            # 检查各个字段
            print("字段分析:")
            print(f"  success: {result.get('success')}")
            print(f"  time_result: {result.get('time_result')}")
            print(f"  ai_time_result: {result.get('ai_time_result')}")
            print(f"  input_content: {result.get('input_content')}")
            
            if result.get('time_result'):
                time_result = result['time_result']
                print(f"  time_result.start_time: {time_result.get('start_time')}")
                print(f"  time_result.target_date: {time_result.get('target_date')}")
                print(f"  time_result.is_all_day: {time_result.get('is_all_day')}")
            
        else:
            print(f"请求失败，响应内容:")
            print(response.text)
            
    except requests.exceptions.ConnectionError:
        print("❌ 无法连接到服务器，请确保Flask应用正在运行")
        print("请运行: python run.py")
    except Exception as e:
        print(f"❌ 调试出错: {e}")

if __name__ == "__main__":
    debug_api()
