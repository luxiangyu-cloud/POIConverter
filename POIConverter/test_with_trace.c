// 测试文件：包含TRACE语句的代码
#include <stdio.h>
#include <stdlib.h>

int test_function_with_trace() {
    TRACE_ALWAYS(( TC_NCS, TT_INFO, "Function started"));
    
    int ret = connect_server();
    if (ret != 0) {
        log_error("Connection failed");
        return FALSE;
    }
    
    int status = process_data();
    TRACE_ALWAYS(( TC_NCS, TT_WARN, "Processing failed with status %d", status));
    if (status != SUCCESS) {
    TRACE_ALWAYS(( TC_NCS, TT_ERROR, "Processing failed with status %d", status));
        cleanup_resources();
        TRACE_ALWAYS(( TC_NCS, TT_ERROR, "Processing failed"));
        return FALSE;
    }
    
    return TRUE;
}
