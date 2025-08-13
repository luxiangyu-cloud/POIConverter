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
import re

# AI agent imports
try:
    from azure.ai.projects import AIProjectClient
    from azure.identity import DefaultAzureCredential
    from azure.core.exceptions import AzureError
    import time
    AI_AVAILABLE = True
except ImportError:
    AI_AVAILABLE = False
    print("⚠️ Azure AI SDK不可用，将使用默认日志生成")

# 加载环境变量
load_dotenv()

class AICodeAnalyzer:
    """AI代码分析器，用于生成TRACE_ALWAYS日志建议"""
    
    def __init__(self):
        self.setup_logging()
        
        # Azure AI配置（从参考项目）
        self.azure_endpoint = "https://aiaot-20250610-resource.services.ai.azure.com/api/projects/aiaot-20250610"
        self.project_client = None
        self.agent = None
        self.thread = None
        
        if AI_AVAILABLE:
            self.init_ai_client()
        else:
            self.logger.warning("⚠️ AI功能不可用，将使用默认日志生成")
    
    def setup_logging(self):
        """设置日志"""
        self.logger = logging.getLogger(f"{__name__}.AICodeAnalyzer")
    
    def init_ai_client(self):
        """初始化Azure AI客户端"""
        try:
            self.logger.info("🤖 初始化Azure AI客户端...")
            self.project_client = AIProjectClient(
                endpoint=self.azure_endpoint,
                credential=DefaultAzureCredential(),
            )
            
            # 创建agent和thread
            self.agent = self.project_client.agents.create_agent(
                model="gpt-4.1-mini",
                name="code-context-analyzer",
                instructions="""You are a C/C++ code analysis expert specializing in Citrix ICA client code.
Your task is to analyze code context and generate appropriate TRACE_ALWAYS log statements.

When analyzing code containing payload.code references:
1. Identify the module/component (e.g., ENGINE, WFCRUN, SESSION, etc.)
2. Determine appropriate log level (usually TRACE_ALWAYS for error scenarios)
3. Generate meaningful log message that provides debugging context
4. Consider the function name, error condition, and surrounding code

Return your response in JSON format:
{
    "module": "MODULE_NAME",
    "log_level": "TRACE_ALWAYS", 
    "log_message": "Descriptive log message with context",
    "reasoning": "Brief explanation of the analysis"
}"""
            )
            
            self.thread = self.project_client.agents.threads.create()
            self.logger.info("✅ Azure AI客户端初始化成功")
            
        except Exception as e:
            self.logger.error(f"❌ Azure AI客户端初始化失败: {e}")
            self.project_client = None
    
    def analyze_code_context(self, file_path, line_number, code_line, surrounding_lines):
        """分析代码上下文并生成TRACE_ALWAYS日志建议"""
        if not self.project_client or not AI_AVAILABLE:
            # 如果AI不可用，返回默认值
            return self._get_default_trace_log(code_line)
        
        try:
            # 构建分析提示
            prompt = self._build_analysis_prompt(file_path, line_number, code_line, surrounding_lines)
            
            # 发送到AI
            response = self._send_to_ai(prompt)
            
            if response:
                return self._parse_ai_response(response)
            else:
                return self._get_default_trace_log(code_line)
                
        except Exception as e:
            self.logger.error(f"❌ AI分析失败: {e}")
            return self._get_default_trace_log(code_line)
    
    def _build_analysis_prompt(self, file_path, line_number, code_line, surrounding_lines):
        """构建AI分析提示"""
        context_before = '\n'.join(surrounding_lines['before'])
        context_after = '\n'.join(surrounding_lines['after'])
        
        prompt = f"""
Analyze this C/C++ code context from Citrix ICA client and generate a TRACE_ALWAYS log statement:

File: {file_path}
Line: {line_number}
Target line: {code_line}

Context (5 lines before):
{context_before}

Context (5 lines after):
{context_after}

Please analyze:
1. What module/component this belongs to (ENGINE, WFCRUN, SESSION, etc.)
2. What error condition is being handled
3. What debugging information would be most valuable
4. Generate an appropriate TRACE_ALWAYS log statement

Respond in JSON format only.
"""
        return prompt
    
    def _send_to_ai(self, prompt):
        """发送提示到AI并获取响应"""
        try:
            self.logger.info("🤖 发送代码分析请求到AI...")
            
            # 添加用户消息
            self.project_client.agents.messages.create(
                thread_id=self.thread.id,
                role="user",
                content=prompt
            )
            
            # 运行agent
            run = self.project_client.agents.runs.create_and_process(
                thread_id=self.thread.id, 
                agent_id=self.agent.id
            )
            
            # 等待完成
            max_wait = 30
            wait_count = 0
            while run.status not in ("completed", "failed", "cancelled") and wait_count < max_wait:
                time.sleep(2)
                run = self.project_client.agents.runs.get(run_id=run.id, thread_id=self.thread.id)
                wait_count += 1
            
            if run.status != "completed":
                self.logger.error(f"❌ AI运行未完成: {run.status}")
                # 获取详细的错误信息
                if hasattr(run, 'last_error') and run.last_error:
                    self.logger.error(f"错误详情: {run.last_error}")
                if hasattr(run, 'failed_at') and run.failed_at:
                    self.logger.error(f"失败时间: {run.failed_at}")
                if hasattr(run, 'cancelled_at') and run.cancelled_at:
                    self.logger.error(f"取消时间: {run.cancelled_at}")
                return None
            
            # 获取响应
            messages = list(self.project_client.agents.messages.list(thread_id=self.thread.id))
            messages = sorted(messages, key=lambda m: getattr(m, 'created_at', 0), reverse=True)
            
            for msg in messages:
                if msg.role == "assistant":
                    self.logger.info("✅ 收到AI分析响应")
                    return str(msg.content)
            
            return None
            
        except Exception as e:
            self.logger.error(f"❌ AI请求失败: {e}")
            return None
    
    def _parse_ai_response(self, response):
        """解析AI响应"""
        try:
            # 尝试提取JSON
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                json_str = json_match.group()
                result = json.loads(json_str)
                
                return {
                    'module': result.get('module', 'ENGINE'),
                    'log_level': result.get('log_level', 'TRACE_ALWAYS'),
                    'log_message': result.get('log_message', 'Code execution trace'),
                    'reasoning': result.get('reasoning', 'AI analysis')
                }
            else:
                self.logger.warning("⚠️ AI响应中未找到JSON格式")
                return self._get_default_trace_log("")
                
        except Exception as e:
            self.logger.error(f"❌ 解析AI响应失败: {e}")
            return self._get_default_trace_log("")
    
    def _get_default_trace_log(self, code_line):
        """获取默认的TRACE_ALWAYS日志"""
        # 基于代码行内容推断模块
        if "SessionManager" in code_line:
            module = "SESSION"
        elif "Engine" in code_line or "WFCRUN" in code_line:
            module = "ENGINE"
        elif "ICA" in code_line:
            module = "ICA"
        else:
            module = "ENGINE"
        
        return {
            'module': module,
            'log_level': 'TRACE_ALWAYS',
            'log_message': 'Error condition detected - adding trace for debugging',
            'reasoning': 'Default fallback when AI is unavailable'
        }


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
        self.branch_name = f"feature-XASUP-7407-trace-logs-{current_time}"
        
        # 初始化AI分析器
        self.ai_analyzer = AICodeAnalyzer()
        
        # 从JSON文件中提取payload.code值
        self.payload_codes = self.extract_payload_codes()
    
    def setup_logging(self):
        """设置日志"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('code_submitter_trace.log', encoding='utf-8'),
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
    
    def get_surrounding_lines(self, lines, target_line_idx, context_size=5):
        """获取目标行周围的上下文代码"""
        start = max(0, target_line_idx - context_size)
        end = min(len(lines), target_line_idx + context_size + 1)
        
        before = lines[start:target_line_idx]
        after = lines[target_line_idx + 1:end]
        
        return {
            'before': before,
            'after': after
        }
    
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
                        if self.modify_file_with_trace_logs(full_path, code):
                            modified_files.append(file_path)
            else:
                self.logger.warning(f"  ⚠️  未找到包含 '{code}' 的文件")
        
        return modified_files
    
    def modify_file_with_trace_logs(self, file_path, code):
        """修改文件，在包含指定代码的行下方添加TRACE_ALWAYS日志"""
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
                    
                    # 获取周围代码上下文
                    surrounding_lines = self.get_surrounding_lines(
                        [l.rstrip('\n') for l in lines], i
                    )
                    
                    # 使用AI分析代码上下文
                    trace_log_info = self.ai_analyzer.analyze_code_context(
                        file_path, i+1, line.strip(), surrounding_lines
                    )
                    
                    # 生成TRACE_ALWAYS日志代码
                    trace_log_line = self.generate_trace_log_line(trace_log_info, line)
                    
                    # 检查下一行是否已经是类似的日志
                    if i + 1 < len(lines) and not self.is_duplicate_log(lines[i + 1], trace_log_line):
                        new_lines.append(trace_log_line + '\n')
                        modified = True
                        self.logger.info(f"    ➕ 添加TRACE_ALWAYS日志: {trace_log_line.strip()}")
                        self.logger.info(f"    🤖 AI分析: {trace_log_info.get('reasoning', 'N/A')}")
                    elif i + 1 >= len(lines):
                        # 如果是文件最后一行，添加日志
                        new_lines.append(trace_log_line + '\n')
                        modified = True
                        self.logger.info(f"    ➕ 在文件末尾添加TRACE_ALWAYS日志")
            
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
    
    def generate_trace_log_line(self, trace_log_info, original_line):
        """生成TRACE_ALWAYS日志代码行"""
        # 分析原始行的缩进
        indent = len(original_line) - len(original_line.lstrip())
        indent_str = original_line[:indent]
        
        # 构建日志语句
        module = trace_log_info.get('module', 'ENGINE')
        log_message = trace_log_info.get('log_message', 'Error condition detected')
        
        # 根据Citrix代码风格生成TRACE_ALWAYS语句
        trace_line = f'{indent_str}TRACE_ALWAYS(("{module}", "{log_message}"));'
        
        return trace_line
    
    def is_duplicate_log(self, next_line, new_trace_line):
        """检查是否已存在类似的日志行，避免重复添加"""
        if 'TRACE_ALWAYS' in next_line or 'TRACE(' in next_line:
            return True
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
        commit_message = f"feat: Add TRACE_ALWAYS logs for payload.code references - XASUP-7407\n\nAdded TRACE_ALWAYS logging statements after lines containing payload.code values to improve debugging capabilities.\nUsed AI analysis to generate contextually appropriate log messages.\nThis change affects {len(modified_files)} files with {len(self.payload_codes)} different payload codes."
        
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
        self.logger.info("🚀 开始执行TRACE_ALWAYS日志添加流程...")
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
        
        self.logger.info("🎉 TRACE_ALWAYS日志添加流程完成！")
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
