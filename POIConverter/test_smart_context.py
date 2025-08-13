#!/usr/bin/env python3
"""
测试智能上下文选择算法
"""

class SmartContextTester:
    def __init__(self):
        self.logger = self._create_mock_logger()
    
    def _create_mock_logger(self):
        """创建模拟日志器"""
        class MockLogger:
            def info(self, msg): print(f"ℹ️  {msg}")
            def warning(self, msg): print(f"⚠️  {msg}")
            def error(self, msg): print(f"❌ {msg}")
        return MockLogger()
    
    def _calculate_context_size(self, target_line, before_lines, after_lines, min_lines, max_lines, default_lines):
        """根据代码复杂度计算所需的上下文大小"""
        complexity_score = 0
        
        # 分析目标行的复杂度
        target_lower = target_line.lower()
        
        # 1. 函数调用复杂度（多参数、嵌套调用）
        paren_count = target_line.count('(')
        if paren_count >= 3:  # 复杂函数调用
            complexity_score += 10
        elif paren_count >= 2:  # 中等复杂度
            complexity_score += 5
        
        # 2. 长行需要更多上下文
        if len(target_line) > 120:
            complexity_score += 8
        elif len(target_line) > 80:
            complexity_score += 4
        
        # 3. 特定模式识别
        complex_patterns = [
            'SendSessionLaunchTelemetryEvent',  # 复杂的遥测函数
            'CtxAnalyticsSendLaunchTelemReportStatus',  # 分析报告函数
            'if.*&&.*||',  # 复杂条件
            'for.*while',   # 嵌套循环
            'switch.*case', # 复杂分支
        ]
        
        for pattern in complex_patterns:
            if pattern.lower() in target_lower:
                complexity_score += 6
                break
        
        # 4. 分析前后文的结构复杂度
        context_complexity = self._analyze_context_complexity(before_lines + after_lines)
        complexity_score += context_complexity
        
        # 5. 根据复杂度分数计算所需行数
        if complexity_score >= 25:
            return min(max_lines, default_lines + 15)  # 高复杂度：35行
        elif complexity_score >= 15:
            return min(max_lines, default_lines + 10)  # 中高复杂度：30行
        elif complexity_score >= 8:
            return min(max_lines, default_lines + 5)   # 中等复杂度：25行
        elif complexity_score >= 3:
            return default_lines                       # 标准复杂度：20行
        else:
            return max(min_lines, default_lines - 5)   # 低复杂度：15行
    
    def _analyze_context_complexity(self, context_lines):
        """分析上下文的复杂度"""
        if not context_lines:
            return 0
            
        complexity = 0
        
        for line in context_lines[-10:]:  # 只分析最近的10行避免性能问题
            line_lower = line.lower().strip()
            
            # 控制结构
            if any(keyword in line_lower for keyword in ['if ', 'for ', 'while ', 'switch ', 'case ']):
                complexity += 2
            
            # 函数定义或调用
            if '(' in line and ')' in line:
                complexity += 1
            
            # 复杂表达式
            if any(op in line for op in ['&&', '||', '?:', '->', '::']):
                complexity += 1
            
            # 宏或预处理指令
            if line_lower.startswith('#'):
                complexity += 1
        
        return min(complexity, 10)  # 限制最大复杂度分数
    
    def _create_smart_context(self, surrounding_lines, target_line, file_path=None):
        """创建智能上下文，根据代码复杂度和内容动态调整行数"""
        before_lines = surrounding_lines.get('before', [])
        after_lines = surrounding_lines.get('after', [])
        
        # 基础配置
        min_lines = 10    # 最少行数
        max_lines = 50    # 最多行数
        default_lines = 20  # 默认行数
        
        # 分析目标行的复杂度来决定上下文大小
        context_size = self._calculate_context_size(target_line, before_lines, after_lines, 
                                                   min_lines, max_lines, default_lines)
        
        # 智能选择前后文（简化版，直接截取）
        smart_before = before_lines[-context_size:] if len(before_lines) > context_size else before_lines
        smart_after = after_lines[:context_size] if len(after_lines) > context_size else after_lines
        
        self.logger.info(f"📊 智能上下文: 前{len(smart_before)}行, 后{len(smart_after)}行 (目标大小: {context_size})")
        
        return {
            'before': smart_before,
            'after': smart_after
        }

def test_smart_context():
    tester = SmartContextTester()
    
    print("🧪 测试智能上下文选择算法\n")
    
    # 测试用例1：简单函数调用
    test_case_1 = {
        'target_line': 'printf("Hello World");',
        'before': ['int main() {', '    int x = 10;'],
        'after': ['    return 0;', '}']
    }
    
    print("📝 测试用例1 - 简单函数调用:")
    print(f"目标行: {test_case_1['target_line']}")
    result1 = tester._create_smart_context(test_case_1, test_case_1['target_line'])
    print(f"结果: 前{len(result1['before'])}行, 后{len(result1['after'])}行")
    print()
    
    # 测试用例2：复杂遥测函数
    test_case_2 = {
        'target_line': 'SendSessionLaunchTelemetryEvent(SESSION_LAUNCH_TELEMETRY_COMPONENT_WFCRUN, "SessionManager.Launch.EngineLoadFailed", "ICA engine load PD failed", SESSION_LAUNCH_TELEMETRY_EVENT_TYPE_ERROR);',
        'before': [
            'if (error_condition) {',
            '    // Handle error case',
            '    log_error("Critical failure");',
            '    cleanup_resources();'
        ] * 5,  # 模拟更多上下文
        'after': [
            '    exit(EXIT_FAILURE);',
            '}',
            '// Recovery logic',
            'restart_session();'
        ] * 5
    }
    
    print("📝 测试用例2 - 复杂遥测函数:")
    print(f"目标行: {test_case_2['target_line'][:60]}...")
    result2 = tester._create_smart_context(test_case_2, test_case_2['target_line'])
    print(f"结果: 前{len(result2['before'])}行, 后{len(result2['after'])}行")
    print()
    
    # 测试用例3：超长复杂函数调用
    test_case_3 = {
        'target_line': '(void)CtxAnalyticsSendLaunchTelemReportStatus(transaction_id.c_str(), "CWA_WFCRun", "SessionManager.Launch.ConnectionFailed", "Engine terminated before connecting.", LAUNCHTELEM_EVENT_TYPE_ERROR, analyticsProperty, analyticsPropertyLen);',
        'before': [
            'if (connection_failed && retry_count > MAX_RETRIES) {',
            '    for (int i = 0; i < connection_list.size(); ++i) {',
            '        if (connection_list[i]->status == FAILED) {',
            '            log_connection_failure(connection_list[i]);',
            '        }',
            '    }',
            '    // Additional complex logic',
            '    switch (failure_type) {',
            '        case NETWORK_ERROR:',
            '            handle_network_error();',
            '            break;'
        ] * 3,
        'after': [
            '            break;',
            '        case TIMEOUT_ERROR:',
            '            handle_timeout_error();',
            '            break;',
            '        default:',
            '            handle_unknown_error();',
            '    }',
            '    cleanup_connections();',
            '}',
            'return false;'
        ] * 3
    }
    
    print("📝 测试用例3 - 超长复杂函数调用:")
    print(f"目标行: {test_case_3['target_line'][:80]}...")
    result3 = tester._create_smart_context(test_case_3, test_case_3['target_line'])
    print(f"结果: 前{len(result3['before'])}行, 后{len(result3['after'])}行")
    print()
    
    # 对比固定20行的方法
    print("📊 对比分析:")
    print(f"简单调用    - 智能: {len(result1['before']) + len(result1['after'])}行 vs 固定: 40行")
    print(f"复杂遥测    - 智能: {len(result2['before']) + len(result2['after'])}行 vs 固定: 40行")
    print(f"超长复杂    - 智能: {len(result3['before']) + len(result3['after'])}行 vs 固定: 40行")
    print()
    
    print("✅ 智能上下文算法的优势:")
    print("   🎯 根据代码复杂度动态调整上下文大小")
    print("   📏 避免简单代码使用过多上下文")
    print("   🔍 为复杂代码提供足够的分析信息")
    print("   ⚡ 优化AI处理效率和准确性")

if __name__ == "__main__":
    test_smart_context()
