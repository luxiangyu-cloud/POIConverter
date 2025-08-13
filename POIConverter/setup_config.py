#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
快速配置脚本 - 帮助设置Citrix Code认证信息
"""

import os
import getpass

def create_env_file():
    """创建.env配置文件"""
    print("🔧 Citrix Code 认证配置向导")
    print("=" * 50)
    
    # 检查.env文件是否已存在
    if os.path.exists('.env'):
        overwrite = input("⚠️  .env文件已存在，是否覆盖？(y/N): ").lower()
        if overwrite != 'y':
            print("❌ 配置取消")
            return
    
    print("\n选择认证方式:")
    print("1. Personal Access Token (推荐)")
    print("2. 用户名和密码")
    
    choice = input("\n请选择 (1/2): ").strip()
    
    env_content = []
    env_content.append("# Citrix Code仓库配置文件")
    env_content.append("# 自动生成于 " + str(datetime.now()))
    env_content.append("")
    
    if choice == "1":
        print("\n📝 配置Personal Access Token:")
        print("1. 访问: https://code.citrite.net/plugins/servlet/access-tokens/manage")
        print("2. 点击 'Create Token'")
        print("3. 权限选择: Repository read, Repository write")
        print("4. 复制生成的Token")
        print()
        
        token = getpass.getpass("请输入你的Personal Access Token: ").strip()
        if token:
            env_content.append("# Personal Access Token (推荐方式)")
            env_content.append(f"CITRIX_CODE_TOKEN={token}")
            env_content.append("")
            env_content.append("# 用户名密码认证 (备用方式)")
            env_content.append("# CITRIX_CODE_USERNAME=your_username")
            env_content.append("# CITRIX_CODE_PASSWORD=your_password")
        else:
            print("❌ Token不能为空")
            return
            
    elif choice == "2":
        print("\n📝 配置用户名和密码:")
        username = input("用户名: ").strip()
        password = getpass.getpass("密码: ").strip()
        
        if username and password:
            env_content.append("# 用户名密码认证")
            env_content.append(f"CITRIX_CODE_USERNAME={username}")
            env_content.append(f"CITRIX_CODE_PASSWORD={password}")
            env_content.append("")
            env_content.append("# Personal Access Token (推荐方式)")
            env_content.append("# CITRIX_CODE_TOKEN=your_token")
        else:
            print("❌ 用户名和密码不能为空")
            return
    else:
        print("❌ 无效选择")
        return
    
    # 添加其他配置
    env_content.extend([
        "",
        "# 其他配置",
        "CITRIX_CODE_URL=https://code.citrite.net",
        "CITRIX_PROJECT_KEY=XD",
        "CITRIX_REPO_SLUG=icaclient",
        "",
        "# 本地代码存储目录",
        "LOCAL_CODE_DIR=icaclient"
    ])
    
    # 写入文件
    try:
        with open('.env', 'w', encoding='utf-8') as f:
            f.write('\n'.join(env_content))
        
        print("\n✅ 配置文件创建成功: .env")
        print("🔒 请确保不要将.env文件提交到版本控制系统")
        
        # 测试配置
        test_config = input("\n是否测试配置？(Y/n): ").lower()
        if test_config != 'n':
            test_connection()
            
    except Exception as e:
        print(f"❌ 创建配置文件失败: {e}")

def test_connection():
    """测试连接配置"""
    print("\n🔍 测试连接配置...")
    
    try:
        from dotenv import load_dotenv
        import requests
        
        load_dotenv()
        
        token = os.getenv('CITRIX_CODE_TOKEN')
        username = os.getenv('CITRIX_CODE_USERNAME') 
        password = os.getenv('CITRIX_CODE_PASSWORD')
        
        headers = {}
        if token:
            headers['Authorization'] = f'Bearer {token}'
            print("🔑 使用Token认证")
        elif username and password:
            import base64
            credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
            headers['Authorization'] = f'Basic {credentials}'
            print("🔑 使用用户名密码认证")
        else:
            print("❌ 没有找到认证信息")
            return
        
        # 测试API连接
        url = "https://code.citrite.net/rest/api/1.0/projects/XD/repos/icaclient"
        response = requests.get(url, headers=headers, timeout=10)
        
        if response.status_code == 200:
            print("✅ 连接测试成功！")
            repo_data = response.json()
            print(f"📁 仓库名称: {repo_data.get('name', 'icaclient')}")
        elif response.status_code == 401:
            print("❌ 认证失败，请检查Token或用户名密码")
        elif response.status_code == 403:
            print("❌ 权限不足，请检查Token权限")
        elif response.status_code == 404:
            print("❌ 仓库不存在或无权限访问")
        else:
            print(f"⚠️  连接异常，状态码: {response.status_code}")
            
    except ImportError:
        print("⚠️  缺少依赖包，请运行: pip install requests python-dotenv")
    except Exception as e:
        print(f"❌ 连接测试失败: {e}")

if __name__ == "__main__":
    from datetime import datetime
    create_env_file()
