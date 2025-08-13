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
                name="citrix-ica-trace-analyzer",
                instructions="""You are a senior Citrix ICA client engineer with 10+ years of experience in debugging and telemetry.
Your expertise includes ICA protocol internals, Windows client architecture, and production debugging methodologies.

CORE COMPETENCIES:
- Deep understanding of Citrix ICA client component architecture
- Expert knowledge of TRACE_ALWAYS logging patterns and best practices  
- Proficiency in C/C++ debugging and error handling patterns
- Experience with production telemetry and diagnostic logging

TECHNICAL SPECIFICATIONS:
- Target Platform: Citrix ICA Client for Windows
- Logging Framework: TRACE_ALWAYS macro system
- Component Modules: ENGINE, WFCRUN, NCS, ICA, SESSION
- Trace Levels: TT_ERROR, TT_WARN, TT_INFO, TT_AOL, TT_VERBOSE

PRIMARY OBJECTIVES:
1. Generate production-ready TRACE_ALWAYS statements for error conditions
2. Optimize log messages for maximum debugging value with minimal overhead
3. Ensure proper component module classification and trace level selection
4. Extract relevant variables from code context for parameterized logging

RESPONSE REQUIREMENTS:
- MANDATORY: Return only valid JSON objects, no additional text
- Focus on actionable debugging information
- Use Citrix-standard terminology and conventions
- Prioritize clarity and technical precision
- Include specific error codes, component states, and variable context

QUALITY STANDARDS:
- Log messages must be technically accurate and professionally written
- Variable extraction must reflect actual code context
- Component classification must align with Citrix architecture
- Trace levels must match error severity and debugging requirements

You will analyze C/C++ code snippets and generate optimal TRACE_ALWAYS logging statements that meet Citrix production standards for debugging and telemetry."""
            )
            
            self.thread = self.project_client.agents.threads.create()
            self.logger.info("✅ Azure AI客户端初始化成功")
            
        except Exception as e:
            self.logger.error(f"❌ Azure AI客户端初始化失败: {e}")
            self.project_client = None
    
    def analyze_code_context(self, file_path, line_number, code_line, surrounding_lines):
        """分析代码上下文并生成TRACE_ALWAYS日志建议"""
        
        # 首先从上下文提取模块名（优先级最高）
        module = self.extract_module_from_context(surrounding_lines)
        
        if not self.project_client or not AI_AVAILABLE:
            # 如果AI不可用，使用上下文分析生成日志
            log_message = self.generate_log_message_from_code(code_line)
            trace_level = self.determine_trace_level_from_context(code_line, surrounding_lines)
            
            return {
                'module': module,  # 使用从上下文提取的模块
                'log_level': 'TRACE_ALWAYS',  # 确保包含log_level字段
                'trace_level': trace_level,   # 确保包含trace_level字段
                'log_message': log_message,   # 确保包含log_message字段
                'reasoning': 'Context-based fallback when AI is unavailable'
            }
        
        try:
            # 构建分析提示
            prompt = self._build_analysis_prompt(file_path, line_number, code_line, surrounding_lines)
            
            # 发送到AI
            response = self._send_to_ai(prompt)
            
            if response:
                ai_result = self._parse_ai_response(response)
                # 强制使用从上下文提取的模块名，覆盖AI返回的模块
                ai_result['module'] = module
                self.logger.info(f"🔄 使用上下文提取的模块覆盖AI结果: {module}")
                return ai_result
            else:
                # AI失败时使用上下文分析
                log_message = self.generate_log_message_from_code(code_line)
                trace_level = self.determine_trace_level_from_context(code_line, surrounding_lines)
                
                return {
                    'module': module,  # 使用从上下文提取的模块
                    'log_level': 'TRACE_ALWAYS',  # 确保包含log_level字段
                    'trace_level': trace_level,   # 确保包含trace_level字段
                    'log_message': log_message,   # 确保包含log_message字段
                    'reasoning': 'Context-based fallback when AI request failed'
                }
                
        except Exception as e:
            self.logger.error(f"❌ AI分析失败: {e}")
            # 异常时使用上下文分析
            log_message = self.generate_log_message_from_code(code_line)
            trace_level = self.determine_trace_level_from_context(code_line, surrounding_lines)
            
            return {
                'module': module,  # 使用从上下文提取的模块
                'log_level': 'TRACE_ALWAYS',  # 确保包含log_level字段
                'trace_level': trace_level,   # 确保包含trace_level字段
                'log_message': log_message,   # 确保包含log_message字段
                'reasoning': 'Context-based fallback due to exception'
            }
    
    def determine_trace_level_from_context(self, code_line, surrounding_lines):
        """根据代码上下文确定恰当的跟踪级别"""
        # 合并前后文代码进行分析
        all_lines = surrounding_lines.get('before', []) + [code_line] + surrounding_lines.get('after', [])
        context_text = ' '.join(all_lines).lower()
        
        # 根据关键词和上下文判断严重程度
        if any(keyword in context_text for keyword in ['failed', 'error', 'failure', 'abort', 'fatal', 'critical']):
            return 'TT_ERROR'
        elif any(keyword in context_text for keyword in ['warning', 'warn', 'deprecated', 'invalid']):
            return 'TT_WARN'
        elif any(keyword in context_text for keyword in ['aol', 'connection', 'network']):
            return 'TT_AOL'
        elif any(keyword in context_text for keyword in ['info', 'status', 'success', 'complete']):
            return 'TT_INFO'
        else:
            # 默认情况，对于payload.code相关的都是错误条件
            if 'payload.code' in context_text:
                return 'TT_ERROR'
            return 'TT_VERBOSE'
    
    def generate_log_message_from_code(self, code_line):
        """根据代码行内容生成简洁的日志消息"""
        if "SessionManager.Launch.EngineLoadFailed" in code_line:
            return "Engine load failed"
        elif "SessionManager.Launch.LogonFailed" in code_line:
            return "Logon failed"
        elif "SessionManager.Launch.Start" in code_line:
            return "Session launch started"
        elif "SessionManager" in code_line:
            return "Session telemetry event"
        elif "Telemetry" in code_line:
            return "Telemetry operation"
        else:
            return "Operation tracking"
    
    def _build_analysis_prompt(self, file_path, line_number, code_line, surrounding_lines):
        """构建AI分析提示"""
        context_before = '\n'.join(surrounding_lines['before'])
        context_after = '\n'.join(surrounding_lines['after'])
        
        prompt = f"""
You are an expert C/C++ code analyst specializing in Citrix ICA client debugging and telemetry.
Your task is to analyze code context and generate optimal TRACE_ALWAYS log statements for production debugging.

CONTEXT ANALYSIS:
File: {file_path}
Line: {line_number}
Target line: {code_line}

Code Context (5 lines before):
{context_before}

Code Context (5 lines after):
{context_after}

ANALYSIS REQUIREMENTS:
1. COMPONENT IDENTIFICATION: Determine the appropriate Citrix component module:
   - ENGINE: Low-level ICA engine operations, driver loading, protocol handling
   - WFCRUN: WinFrame client runtime, session management, connection handling  
   - NCS: Network connection services, authentication, session establishment
   - ICA: ICA protocol operations, virtual channels, display rendering
   - SESSION: Session lifecycle, user logon/logoff, session state management

2. ERROR SEVERITY ASSESSMENT: Choose the most appropriate trace level:
   - TT_ERROR: Critical failures, fatal errors, system crashes, security issues
   - TT_WARN: Non-fatal warnings, deprecated functionality, recoverable errors
   - TT_INFO: Important state changes, successful operations, milestone events
   - TT_AOL: Network connectivity, AOL-specific operations, connection diagnostics
   - TT_VERBOSE: Detailed debugging, function entry/exit, parameter values

3. LOG MESSAGE OPTIMIZATION:
   - Use present tense, active voice ("Engine fails to load" not "Engine failed")
   - Include specific technical details (driver names, error codes, component states)
   - Focus on actionable debugging information
   - Keep messages under 80 characters when possible
   - Use standard Citrix terminology and abbreviations

4. VARIABLE EXTRACTION:
   - CRITICAL: Only include format specifiers if variables are CLEARLY VISIBLE in the provided code context
   - Scan for available variables in immediate scope (function parameters, local variables, globals)
   - Match format specifiers to variable types (%s for strings, %d for integers, %x for hex)
   - If no variables are clearly available, create a simple message without format specifiers
   - Prioritize error codes, status values, names that are explicitly declared

CRITICAL OUTPUT REQUIREMENTS:
- Respond with ONLY a valid JSON object
- No explanations, markdown formatting, or additional text
- Ensure all JSON fields are properly formatted

RESPONSE FORMAT:
{{
    "module": "COMPONENT_NAME",
    "log_level": "TRACE_ALWAYS",
    "trace_level": "TT_LEVEL",
    "log_message": "Optimized log message",
    "variables": ["actual_var1", "actual_var2"],
    "reasoning": "Brief technical justification"
}}

EXAMPLES:
{{
    "module": "ENGINE",
    "log_level": "TRACE_ALWAYS",
    "trace_level": "TT_ERROR",
    "log_message": "ICA engine fails to load PD %s with error %d",
    "variables": ["pszDriverName", "dwErrorCode"],
    "reasoning": "Critical engine failure with specific driver and error context"
}}

{{
    "module": "NCS",
    "log_level": "TRACE_ALWAYS", 
    "trace_level": "TT_ERROR",
    "log_message": "Session disconnects before logon completion",
    "reasoning": "Authentication failure requiring error-level logging"
}}

ANALYZE THE PROVIDED CODE CONTEXT AND GENERATE THE OPTIMAL TRACE_ALWAYS STATEMENT.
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
                    # 处理消息内容，可能是字符串或包含content的对象
                    content = msg.content
                    if isinstance(content, list) and len(content) > 0:
                        # 如果是数组，取第一个元素
                        first_item = content[0]
                        if hasattr(first_item, 'text') and hasattr(first_item.text, 'value'):
                            return first_item.text.value
                        elif isinstance(first_item, dict) and 'text' in first_item:
                            if isinstance(first_item['text'], dict) and 'value' in first_item['text']:
                                return first_item['text']['value']
                    elif isinstance(content, str):
                        return content
                    else:
                        return str(content)
            
            return None
            
        except Exception as e:
            self.logger.error(f"❌ AI请求失败: {e}")
            return None
    
    def _parse_ai_response(self, response):
        """解析AI响应"""
        try:
            self.logger.info(f"🔍 原始AI响应: {response[:200]}...")
            
            # 清理响应文本，移除可能的markdown格式
            cleaned_response = response.strip()
            if cleaned_response.startswith('```json'):
                cleaned_response = cleaned_response[7:]
            if cleaned_response.endswith('```'):
                cleaned_response = cleaned_response[:-3]
            cleaned_response = cleaned_response.strip()
            
            # 尝试多种方式提取JSON
            json_str = None
            
            # 方法1: 直接解析整个响应
            try:
                result = json.loads(cleaned_response)
                json_str = cleaned_response
            except:
                pass
            
            # 方法2: 查找第一个完整的JSON对象
            if not json_str:
                json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', cleaned_response, re.DOTALL)
                if json_match:
                    json_str = json_match.group()
                    try:
                        result = json.loads(json_str)
                    except:
                        json_str = None
            
            # 方法3: 更宽松的JSON提取
            if not json_str:
                start_idx = cleaned_response.find('{')
                end_idx = cleaned_response.rfind('}')
                if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                    json_str = cleaned_response[start_idx:end_idx+1]
                    try:
                        result = json.loads(json_str)
                    except:
                        json_str = None
            
            if json_str and result:
                self.logger.info(f"✅ 成功解析AI响应JSON: {json_str}")
                
                # 确保必需字段存在
                parsed_result = {
                    'module': result.get('module', 'NCS'),
                    'log_level': result.get('log_level', 'TRACE_ALWAYS'),
                    'trace_level': result.get('trace_level', 'TT_ERROR'),
                    'log_message': result.get('log_message', 'Operation tracking'),
                    'variables': result.get('variables', []),  # 支持变量列表
                    'reasoning': result.get('reasoning', 'AI analysis')
                }
                
                # 验证log_level和log_message字段
                if not parsed_result['log_level']:
                    parsed_result['log_level'] = 'TRACE_ALWAYS'
                if not parsed_result['log_message']:
                    parsed_result['log_message'] = 'Operation tracking'
                
                # 验证trace_level字段，确保在允许的值范围内
                valid_trace_levels = ['TT_VERBOSE', 'TT_INFO', 'TT_WARN', 'TT_AOL', 'TT_ERROR']
                if parsed_result['trace_level'] not in valid_trace_levels:
                    parsed_result['trace_level'] = 'TT_ERROR'  # 默认使用错误级别
                
                self.logger.info(f"📋 解析结果 - 模块: {parsed_result['module']}, 日志级别: {parsed_result['log_level']}, 跟踪级别: {parsed_result['trace_level']}, 消息: {parsed_result['log_message']}")
                return parsed_result
            else:
                self.logger.warning("⚠️ AI响应中未找到有效JSON格式")
                return self._get_default_trace_log("")
                
        except Exception as e:
            self.logger.error(f"❌ 解析AI响应失败: {e}")
            self.logger.error(f"响应内容: {response}")
            return self._get_default_trace_log("")
    
    def _get_default_trace_log(self, code_line):
        """获取默认的TRACE_ALWAYS日志"""
        return {
            'module': 'NCS',  # 默认模块，会在analyze_code_context中被覆盖
            'log_level': 'TRACE_ALWAYS',  # 确保包含log_level字段
            'trace_level': 'TT_ERROR',  # 默认使用错误级别
            'log_message': 'Telemetry operation',  # 确保包含log_message字段
            'reasoning': 'Default fallback when AI is unavailable'
        }
    
    def extract_module_from_context(self, surrounding_lines):
        """从上下文代码中提取TRACE_ALWAYS使用的模块名"""
        # 合并前后文代码
        all_lines = surrounding_lines.get('before', []) + surrounding_lines.get('after', [])
        
        # 查找TRACE_ALWAYS模式: TRACE_ALWAYS(( TC_MODULE, ...
        import re
        for line in all_lines:
            match = re.search(r'TRACE_ALWAYS\(\(\s*TC_(\w+)', line)
            if match:
                module = match.group(1)
                self.logger.info(f"🔍 从上下文TRACE_ALWAYS提取到模块: TC_{module}")
                return module
        
        # 如果没有找到TRACE_ALWAYS，查找其他TRACE模式
        for line in all_lines:
            match = re.search(r'TRACE\(\(\s*TC_(\w+)', line)
            if match:
                module = match.group(1)
                self.logger.info(f"🔍 从上下文TRACE提取到模块: TC_{module}")
                return module
        
        # 如果仍然没有找到，扩大搜索范围到整个文件
        self.logger.info("🔍 未在上下文中找到TRACE模块，使用默认推断")
        
        # 基于代码内容推断模块
        context_text = ' '.join(all_lines).lower()
        if "sessionmanager.launch.engineloadfailed" in context_text:
            self.logger.info(f"🔍 基于SessionManager.Launch.EngineLoadFailed推断模块: NCS")
            return "NCS"
        elif "sessionmanager.launch.logonfailed" in context_text:
            self.logger.info(f"🔍 基于SessionManager.Launch.LogonFailed推断模块: NCS")
            return "NCS"
        elif "sessionmanager" in context_text:
            self.logger.info(f"🔍 基于SessionManager推断模块: NCS")
            return "NCS"
        elif "engine" in context_text or "wfcrun" in context_text:
            self.logger.info(f"🔍 基于Engine/WFCRUN推断模块: ENGINE")
            return "ENGINE"
        elif "ica" in context_text:
            self.logger.info(f"🔍 基于ICA推断模块: ICA")
            return "ICA"
        else:
            self.logger.info(f"🔍 使用默认模块: NCS")
            return "NCS"  # 默认模块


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
        
        # 从AI分析结果中获取字段
        module = trace_log_info.get('module', 'NCS')
        log_level = trace_log_info.get('log_level', 'TRACE_ALWAYS')
        trace_level = trace_log_info.get('trace_level', 'TT_ERROR')
        log_message = trace_log_info.get('log_message', 'Operation tracking')
        variables = trace_log_info.get('variables', [])
        
        # 确保log_level是TRACE_ALWAYS格式（如果AI返回其他格式，统一转换）
        if log_level not in ['TRACE_ALWAYS', 'TRACE']:
            log_level = 'TRACE_ALWAYS'
        
        # 验证trace_level在允许的值范围内
        valid_trace_levels = ['TT_VERBOSE', 'TT_INFO', 'TT_WARN', 'TT_AOL', 'TT_ERROR']
        if trace_level not in valid_trace_levels:
            trace_level = 'TT_ERROR'  # 默认使用错误级别
        
        # 检查日志消息中是否有格式说明符
        format_specifiers = self.count_format_specifiers(log_message)
        
        # 根据Citrix代码风格生成日志语句
        if format_specifiers > 0 and variables:
            # 带变量的格式
            var_str = ', '.join(variables[:format_specifiers])  # 只取需要的变量数量
            trace_line = f'{indent_str}{log_level}(( TC_{module}, {trace_level}, "{log_message}", {var_str}));'
        elif format_specifiers > 0 and not variables:
            # 有格式说明符但没有变量，从原始代码行推断变量
            inferred_vars = self.infer_variables_from_context(original_line, format_specifiers)
            if inferred_vars:
                var_str = ', '.join(inferred_vars)
                trace_line = f'{indent_str}{log_level}(( TC_{module}, {trace_level}, "{log_message}", {var_str}));'
            else:
                # 如果无法推断变量，移除格式说明符
                clean_message = self.remove_format_specifiers(log_message)
                trace_line = f'{indent_str}{log_level}(( TC_{module}, {trace_level}, "{clean_message}"));'
        else:
            # 简单格式，无变量
            trace_line = f'{indent_str}{log_level}(( TC_{module}, {trace_level}, "{log_message}"));'
        
        self.logger.info(f"🔧 生成日志行 - 级别: {log_level}, 模块: TC_{module}, 跟踪级别: {trace_level}, 消息: {log_message}")
        
        return trace_line
    
    def count_format_specifiers(self, message):
        """计算消息中格式说明符的数量"""
        import re
        # 匹配 %s, %d, %c, %x, %f 等格式说明符
        specifiers = re.findall(r'%[sdcxfg]', message)
        return len(specifiers)
    
    def remove_format_specifiers(self, message):
        """移除消息中的格式说明符"""
        import re
        # 移除 %s, %d, %c, %x, %f 等，并清理多余空格
        clean_message = re.sub(r'\s*%[sdcxfg]\s*', ' ', message)
        clean_message = re.sub(r'\s+', ' ', clean_message).strip()
        # 清理可能的多余介词
        clean_message = re.sub(r'\s+(for|with|of)\s*$', '', clean_message)
        return clean_message
    
    def infer_variables_from_context(self, original_line, count):
        """从原始代码行推断可能的变量名"""
        # 简单的变量推断逻辑
        common_vars = ['error_code', 'status', 'driver_name', 'session_id', 'result']
        
        # 基于代码内容推断
        if 'driver' in original_line.lower():
            return ['driver_name'][:count]
        elif 'error' in original_line.lower():
            return ['error_code'][:count]
        elif 'status' in original_line.lower():
            return ['status'][:count]
        else:
            return common_vars[:count]
    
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
