#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import os
import subprocess
import sys
import logging
import requests
from datetime import datetime
from dotenv import load_dotenv
import tempfile

# 加载环境变量
load_dotenv()

class CodeSubmitter:
    def __init__(self):
        self.setup_logging()
        
        # Citrix Code配置
        self.citrix_code_url = "https://code.citrite.net"
        self.project_key = "XD"
        self.repo_slug = "icaclient"
        
        # API endpoints
        self.base_api_url = f"{self.citrix_code_url}/rest/api/1.0"
        self.project_url = f"{self.base_api_url}/projects/{self.project_key}"
        self.repo_url = f"{self.project_url}/repos/{self.repo_slug}"
        
        # 认证信息
        self.token = os.getenv('CITRIX_CODE_TOKEN')
        self.username = os.getenv('CITRIX_CODE_USERNAME')
        self.password = os.getenv('CITRIX_CODE_PASSWORD')
        
        # 仓库配置
        self.repo_dir = "icaclient"
        self.json_file = "Production_SessionLaunchPOI_TopErrors.json"
        
        # 生成分支名称，包含当前时间（精确到分钟）
        current_time = datetime.now().strftime("%Y%m%d-%H%M")
        self.branch_name = f"feature-XASUP-7407-{current_time}"
        
        # 从JSON文件中提取payload.code值
        self.payload_codes = self.extract_payload_codes()
    
    def setup_logging(self):
        """设置日志"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('code_submitter.log', encoding='utf-8'),
                logging.StreamHandler(sys.stdout)
            ]
        )
        self.logger = logging.getLogger(__name__)
    def extract_payload_codes(self):
        """从JSON文件中提取所有payload.code值"""
        try:
            with open(self.json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            codes = [item.get('payload.code', '') for item in data if 'payload.code' in item]
            self.logger.info(f"✅ 提取到 {len(codes)} 个payload.code值")
            for code in codes:
                self.logger.info(f"  - {code}")
            return codes
        except Exception as e:
            self.logger.error(f"❌ 读取JSON文件失败: {e}")
            return []
    
    def get_clone_url(self):
        """获取仓库克隆URL"""
        try:
            self.logger.info("🔍 获取仓库克隆URL...")
            
            # 构建请求头
            headers = {}
            if self.token:
                headers['Authorization'] = f'Bearer {self.token}'
            elif self.username and self.password:
                import base64
                credentials = base64.b64encode(f"{self.username}:{self.password}".encode()).decode()
                headers['Authorization'] = f'Basic {credentials}'
            
            # 获取仓库信息
            response = requests.get(f"{self.repo_url}", headers=headers, timeout=10)
            
            if response.status_code == 200:
                repo_data = response.json()
                
                http_url = None
                ssh_url = None
                
                # 查找HTTP和SSH克隆链接
                if 'links' in repo_data and 'clone' in repo_data['links']:
                    for link in repo_data['links']['clone']:
                        if link.get('name') == 'http':
                            http_url = link.get('href')
                            self.logger.info(f"找到HTTP克隆URL: {http_url}")
                        elif link.get('name') == 'ssh':
                            ssh_url = link.get('href')
                            self.logger.info(f"找到SSH克隆URL: {ssh_url}")
                
                # 如果没有找到URL，构造标准URL
                if not http_url and not ssh_url:
                    http_url = f"{self.citrix_code_url}/scm/{self.project_key.lower()}/{self.repo_slug}.git"
                    ssh_url = f"ssh://git@code.citrite.net:7999/{self.project_key.lower()}/{self.repo_slug}.git"
                    self.logger.info(f"构造标准HTTP URL: {http_url}")
                    self.logger.info(f"构造标准SSH URL: {ssh_url}")
                
                return http_url, ssh_url
            else:
                self.logger.error(f"❌ 获取仓库信息失败: {response.status_code}")
                return None, None
                
        except Exception as e:
            self.logger.error(f"❌ 获取克隆URL失败: {e}")
            return None, None
    def run_command(self, command, cwd=None):
        """执行命令并返回结果"""
        try:
            self.logger.info(f"🔄 执行命令: {command}")
            result = subprocess.run(
                command, 
                shell=True, 
                cwd=cwd, 
                capture_output=True, 
                text=True, 
                encoding='utf-8'
            )
            
            if result.returncode != 0:
                self.logger.error(f"❌ 命令执行失败: {result.stderr}")
                return False, result.stderr
            
            self.logger.info(f"✅ 命令执行成功")
            if result.stdout.strip():
                self.logger.info(f"输出: {result.stdout.strip()}")
            return True, result.stdout
        except Exception as e:
            self.logger.error(f"❌ 执行命令时出错: {e}")
            return False, str(e)
    
    def clone_repository(self):
        """克隆仓库，优先使用SSH"""
        self.logger.info("📥 开始克隆仓库...")
        
        # 如果目录已存在，先删除
        if os.path.exists(self.repo_dir):
            self.logger.info(f"🗑️ 删除已存在的目录: {self.repo_dir}")
            success, _ = self.run_command(f"rmdir /s /q {self.repo_dir}")
            if not success:
                self.run_command(f"rm -rf {self.repo_dir}")
        
        # 获取克隆URL
        http_url, ssh_url = self.get_clone_url()
        if not http_url and not ssh_url:
            self.logger.error("❌ 无法获取克隆URL")
            return False
        
        # 准备克隆方法列表（优先SSH）
        clone_methods = []
        
        # SSH克隆（优先尝试，避免OAuth问题）
        if ssh_url:
            clone_methods.append(("SSH", ssh_url))
        
        # 如果SSH URL不存在，构造标准SSH URL
        if not ssh_url:
            standard_ssh_url = f"ssh://git@code.citrite.net:7999/{self.project_key.lower()}/{self.repo_slug}.git"
            clone_methods.append(("SSH (标准)", standard_ssh_url))
        
        # HTTP克隆（备用方案）
        if http_url:
            if self.token:
                # 使用token的HTTP URL
                authenticated_url = http_url.replace("https://", f"https://x-token-auth:{self.token}@")
                clone_methods.append(("HTTP (Token)", authenticated_url))
            elif self.username and self.password:
                # 使用用户名密码的HTTP URL
                authenticated_url = http_url.replace("https://", f"https://{self.username}:{self.password}@")
                clone_methods.append(("HTTP (Basic)", authenticated_url))
            
            # 普通HTTP URL（可能需要交互式认证）
            clone_methods.append(("HTTP", http_url))
        
        # 尝试每种克隆方法
        for method_name, clone_url in clone_methods:
            self.logger.info(f"📥 尝试{method_name}克隆: {clone_url.replace(self.token or 'token', '***') if self.token else clone_url}")
            
            success, output = self.run_command(f"git clone {clone_url}")
            if success:
                self.logger.info(f"✅ {method_name}克隆成功")
                return True
            else:
                self.logger.warning(f"⚠️ {method_name}克隆失败，尝试下一种方法")
        
        self.logger.error("❌ 所有克隆方法都失败了")
        self.logger.info("💡 请检查:")
        self.logger.info("   1. 网络连接和VPN状态")
        self.logger.info("   2. SSH密钥配置 (ssh -T git@code.citrite.net)")
        self.logger.info("   3. Personal Access Token是否有效")
        self.logger.info("   4. 用户名和密码是否正确")
        return False
    
    def create_and_checkout_branch(self):
        """创建并切换到新分支"""
        self.logger.info(f"🌿 创建并切换到分支: {self.branch_name}")
        
        # 切换到仓库目录
        repo_path = os.path.abspath(self.repo_dir)
        if not os.path.exists(repo_path):
            self.logger.error(f"❌ 仓库目录不存在: {repo_path}")
            return False
        
        # 创建并切换到新分支
        success, _ = self.run_command(f"git checkout -b {self.branch_name}", cwd=repo_path)
        return success
    
    def find_and_modify_files(self):
        """查找包含payload.code的文件并修改"""
        self.logger.info("🔍 正在查找包含payload.code的文件...")
        
        repo_path = os.path.abspath(self.repo_dir)
        modified_files = []
        
        for code in self.payload_codes:
            if not code:
                continue
            
            self.logger.info(f"\n🎯 搜索代码: {code}")
            
            # 使用git grep搜索包含该代码的文件
            success, output = self.run_command(
                f'git grep -l "{code}"', 
                cwd=repo_path
            )
            
            if success and output.strip():
                files = output.strip().split('\n')
                for file_path in files:
                    full_path = os.path.join(repo_path, file_path)
                    if os.path.exists(full_path):
                        self.logger.info(f"  📄 找到文件: {file_path}")
                        if self.modify_file(full_path, code):
                            modified_files.append(file_path)
            else:
                self.logger.warning(f"  ⚠️  未找到包含 '{code}' 的文件")
        
        return modified_files
    
    def modify_file(self, file_path, code):
        """修改文件，在包含指定代码的行下方添加空行"""
        try:
            self.logger.info(f"  ✏️  修改文件: {file_path}")
            
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()
            
            modified = False
            new_lines = []
            
            for i, line in enumerate(lines):
                new_lines.append(line)
                
                # 检查当前行是否包含目标代码
                if code in line:
                    self.logger.info(f"    📍 找到代码行 {i+1}: {line.strip()}")
                    
                    # 检查下一行是否已经是空行
                    if i + 1 < len(lines) and lines[i + 1].strip() != "":
                        new_lines.append('\n')
                        modified = True
                        self.logger.info(f"    ➕ 在第 {i+2} 行添加空行")
                    elif i + 1 >= len(lines):
                        # 如果是文件最后一行，添加空行
                        new_lines.append('\n')
                        modified = True
                        self.logger.info(f"    ➕ 在文件末尾添加空行")
            
            if modified:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.writelines(new_lines)
                self.logger.info(f"  ✅ 文件修改完成")
                return True
            else:
                self.logger.info(f"  ℹ️  文件无需修改")
                return False
        
        except Exception as e:
            self.logger.error(f"  ❌ 修改文件失败: {e}")
            return False
    
    def commit_and_push_changes(self, modified_files):
        """提交并推送更改"""
        if not modified_files:
            self.logger.warning("⚠️  没有文件被修改，无需提交")
            return False
        
        repo_path = os.path.abspath(self.repo_dir)
        
        self.logger.info("📝 准备提交更改...")
        
        # 添加修改的文件
        for file_path in modified_files:
            success, _ = self.run_command(f"git add {file_path}", cwd=repo_path)
            if not success:
                self.logger.error(f"❌ 添加文件失败: {file_path}")
                return False
        
        # 提交更改
        commit_message = f"feat: Add blank lines after payload.code references for XASUP-7407\n\nAdded blank lines after lines containing payload.code values to improve code readability.\nThis change affects {len(modified_files)} files with {len(self.payload_codes)} different payload codes."
        
        success, _ = self.run_command(
            f'git commit -m "{commit_message}"', 
            cwd=repo_path
        )
        
        if not success:
            self.logger.error("❌ 提交失败")
            return False
        
        # 推送到远程分支
        self.logger.info(f"🚀 推送分支到远程: {self.branch_name}")
        success, _ = self.run_command(
            f"git push origin {self.branch_name}", 
            cwd=repo_path
        )
        
        if success:
            self.logger.info("✅ 代码已成功推送到远程分支")
            self.logger.info(f"🌐 分支链接: {self.citrix_code_url}/projects/{self.project_key}/repos/{self.repo_slug}/compare/commits?sourceBranch={self.branch_name}")
        
        return success
    
    def run(self):
        """执行完整的工作流程"""
        self.logger.info("🚀 开始执行代码提交流程...")
        self.logger.info(f"📊 目标分支: {self.branch_name}")
        self.logger.info(f"📄 JSON文件: {self.json_file}")
        self.logger.info(f"🎯 需要处理的payload.code数量: {len(self.payload_codes)}")
        
        if not self.payload_codes:
            self.logger.error("❌ 没有找到payload.code值，退出")
            return False
        
        # 步骤1: 克隆仓库
        if not self.clone_repository():
            self.logger.error("❌ 克隆仓库失败，退出")
            return False
        
        # 步骤2: 创建并切换分支
        if not self.create_and_checkout_branch():
            self.logger.error("❌ 创建分支失败，退出")
            return False
        
        # 步骤3: 查找并修改文件
        modified_files = self.find_and_modify_files()
        
        # 步骤4: 提交并推送更改
        if not self.commit_and_push_changes(modified_files):
            self.logger.error("❌ 提交推送失败")
            return False
        
        self.logger.info("🎉 工作流程完成！")
        return True

def main():
    """主函数"""
    submitter = CodeSubmitter()
    
    try:
        success = submitter.run()
        if success:
            print("\n✅ 所有操作成功完成！")
            sys.exit(0)
        else:
            print("\n❌ 操作失败！")
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n⚠️  操作被用户中断")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ 发生未知错误: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
