/**
 * main.c - 小米AIoT实训箱 主程序
 * 
 * 功能：通过串口接收PC端仿真数据，控制E5屏幕、RGB-LED、电机等
 * 
 * 编译环境：GD32 Embedded Builder / SEGGER Embedded Studio
 * 目标芯片：GD32F330F8P6 (U板主控) 或 GD32F4xx
 * 
 * 串口协议（115200, 8N1）：
 *   @SCENE:scene_id\n
 *   @STRATEGY:name\n
 *   @HOUR:hour,price,load,pv,home_soc,ev_soc\n
 *   @LED:color,semantic\n
 *   @RESET\n
 */

#include "gd32f30x.h"       // 根据实际芯片型号调整头文件
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

/* ================================================================
 * 引脚定义（需要根据实际接线调整）
 * ================================================================
 * UART:    TX=PA9, RX=PA10  (USART1)
 * LED点阵: 通过SPI或GPIO控制 GD32F330F8P6 + TM1624
 * 电机:    PWM输出 (PA6 - TIMER2_CH0)
 * 备用GPIO: PB0, PB1
 */

/* ================================================================
 * 全局变量
 * ================================================================ */
static char current_scene[32] = "A_weekday_commute";
static char current_strategy[32] = "collaborative_dp";
static int current_hour = 0;
static float current_price = 0.0f;
static float current_load = 0.0f;
static float current_pv = 0.0f;
static int current_home_soc = 50;   // 百分比 0-100
static int current_ev_soc = 50;     // 百分比 0-100
static char current_led_color[16] = "white";
static char current_semantic[32] = "idle";

/* 接收缓冲区 */
#define RX_BUF_SIZE  128
static char rx_buf[RX_BUF_SIZE];
static int rx_index = 0;

/* ================================================================
 * 函数声明
 * ================================================================ */
static void system_init(void);
static void uart_init(void);
static void uart_send_string(const char *str);
static void pwm_init(void);
static void set_motor_speed(int percent);
static void led_matrix_init(void);
static void set_led_color(const char *color);
static void parse_command(const char *cmd);
static void display_update(void);
static void delay_ms(uint32_t ms);

/* ================================================================
 * 系统初始化
 * ================================================================ */
static void system_init(void)
{
    /* 使能外设时钟 */
    rcu_periph_clock_enable(RCU_GPIOA);
    rcu_periph_clock_enable(RCU_GPIOB);
    rcu_periph_clock_enable(RCU_USART1);
    rcu_periph_clock_enable(RCU_TIMER2);
    rcu_periph_clock_enable(RCU_AF);
    
    /* 配置调试串口 (USART1, PA9=TX, PA10=RX) */
    gpio_init(GPIOA, GPIO_MODE_AF_PP, GPIO_OSPEED_50MHZ, GPIO_PIN_9);
    gpio_init(GPIOA, GPIO_MODE_IN_FLOATING, GPIO_OSPEED_50MHZ, GPIO_PIN_10);
}

/* ================================================================
 * UART初始化
 * ================================================================ */
static void uart_init(void)
{
    usart_deinit(USART1);
    usart_baudrate_set(USART1, 115200);
    usart_word_length_set(USART1, USART_WL_8BIT);
    usart_stop_bit_set(USART1, USART_STB_1BIT);
    usart_parity_config(USART1, USART_PM_NONE);
    usart_hardware_flow_rts_config(USART1, USART_RTS_DISABLE);
    usart_hardware_flow_cts_config(USART1, USART_CTS_DISABLE);
    usart_receive_config(USART1, USART_RECEIVE_ENABLE);
    usart_transmit_config(USART1, USART_TRANSMIT_ENABLE);
    usart_enable(USART1);
    
    /* 使能接收中断 */
    nvic_irq_enable(USART1_IRQn, 0, 0);
    usart_interrupt_enable(USART1, USART_INT_RBNE);
}

/* ================================================================
 * UART发送字符串
 * ================================================================ */
static void uart_send_string(const char *str)
{
    while (*str) {
        while (usart_flag_get(USART1, USART_FLAG_TBE) == RESET);
        usart_data_transmit(USART1, (uint8_t)(*str));
        str++;
    }
    /* 发送换行 */
    while (usart_flag_get(USART1, USART_FLAG_TBE) == RESET);
    usart_data_transmit(USART1, '\n');
}

/* ================================================================
 * UART接收中断处理
 * ================================================================ */
void USART1_IRQHandler(void)
{
    if (usart_interrupt_flag_get(USART1, USART_INT_FLAG_RBNE) != RESET) {
        uint8_t c = (uint8_t)usart_data_receive(USART1);
        
        if (c == '\n' || rx_index >= RX_BUF_SIZE - 1) {
            rx_buf[rx_index] = '\0';
            /* 解析并执行命令 */
            parse_command(rx_buf);
            /* 发送ACK */
            uart_send_string("OK");
            rx_index = 0;
        } else if (c != '\r') {
            rx_buf[rx_index++] = c;
        }
    }
}

/* ================================================================
 * PWM初始化（电机控制）
 * ================================================================ */
static void pwm_init(void)
{
    timer_oc_parameter_struct timer_ocintpara;
    timer_parameter_struct timer_initpara;
    
    /* PA6 - TIMER2_CH0 */
    gpio_init(GPIOA, GPIO_MODE_AF_PP, GPIO_OSPEED_50MHZ, GPIO_PIN_6);
    gpio_pin_remap_config(GPIO_TIMER2_PARTIAL_REMAP1, ENABLE);
    
    timer_deinit(TIMER2);
    
    /* TIMER2配置，PWM频率=1kHz */
    timer_initpara.prescaler         = 107;       /* 108MHz / 108 = 1MHz */
    timer_initpara.period            = 999;       /* 1MHz / 1000 = 1kHz */
    timer_initpara.clockdivision     = TIMER_CKDIV_DIV1;
    timer_initpara.counterdirection  = TIMER_COUNTER_UP;
    timer_initpara.alignedmode       = TIMER_COUNTER_EDGE;
    timer_init(TIMER2, &timer_initpara);
    
    /* CH0 - PWM1 */
    timer_ocintpara.ocpolarity  = TIMER_OC_POLARITY_HIGH;
    timer_ocintpara.outputstate = TIMER_CCX_ENABLE;
    timer_ocintpara.ocidlestate = TIMER_OC_IDLE_STATE_LOW;
    timer_channel_output_config(TIMER2, TIMER_CH_0, &timer_ocintpara);
    
    timer_channel_output_pulse_value_config(TIMER2, TIMER_CH_0, 0);
    timer_channel_output_mode_config(TIMER2, TIMER_CH_0, TIMER_OC_MODE_PWM1);
    timer_channel_output_shadow_config(TIMER2, TIMER_CH_0, TIMER_OC_SHADOW_DISABLE);
    
    timer_auto_reload_shadow_enable(TIMER2);
    timer_enable(TIMER2);
}

/* ================================================================
 * 设置电机转速
 * ================================================================ */
static void set_motor_speed(int percent)
{
    if (percent < 0) percent = 0;
    if (percent > 100) percent = 100;
    
    /* 将百分比(0-100)映射到PWM占空比(0-999) */
    uint32_t pulse = (uint32_t)(percent * 999 / 100);
    timer_channel_output_pulse_value_config(TIMER2, TIMER_CH_0, pulse);
    
    char msg[32];
    snprintf(msg, sizeof(msg), "MOTOR:%d%%", percent);
    uart_send_string(msg);
}

/* ================================================================
 * LED矩阵初始化（通过SPI或I2C控制TM1624）
 * ================================================================ */
static void led_matrix_init(void)
{
    /* 
     * 这里需要根据S板的具体型号实现
     * S板包含 5x10 RGB-LED点阵(通过GD32F330F8P6 MCU + TM1624)
     * 如果是通过I2C通信，需要用 I2C 协议发送控制指令
     * 
     * 简单实现：先通过GPIO模拟初始化
     */
}

/* ================================================================
 * 设置LED颜色
 * ================================================================ */
static void set_led_color(const char *color)
{
    /*
     * 颜色映射：
     *   green  -> LED点阵显示绿色 (光伏供电)
     *   blue   -> LED点阵显示蓝色 (电网充电)
     *   orange -> LED点阵显示橙色 (电池放电)
     *   red    -> LED点阵显示红色 (告警)
     *   white  -> LED点阵显示白色 (平衡)
     * 
     * 具体实现需要根据S板的通信协议编码
     */
    uart_send_string("LED_SET");
}

/* ================================================================
 * 命令解析器
 * ================================================================ */
static void parse_command(const char *cmd)
{
    if (cmd == NULL || cmd[0] == '\0') return;
    
    if (cmd[0] == '@') {
        /* 提取命令类型 */
        char cmd_type[16];
        const char *params = NULL;
        
        const char *colon = strchr(cmd, ':');
        if (colon == NULL) return;
        
        size_t len = (size_t)(colon - cmd) - 1;  // 跳过@
        if (len >= sizeof(cmd_type)) len = sizeof(cmd_type) - 1;
        strncpy(cmd_type, cmd + 1, len);
        cmd_type[len] = '\0';
        params = colon + 1;
        
        if (strcmp(cmd_type, "SCENE") == 0) {
            strncpy(current_scene, params, sizeof(current_scene) - 1);
            display_update();
            
        } else if (strcmp(cmd_type, "STRATEGY") == 0) {
            strncpy(current_strategy, params, sizeof(current_strategy) - 1);
            display_update();
            
        } else if (strcmp(cmd_type, "HOUR") == 0) {
            /* 格式: hour,price,load,pv,home_soc,ev_soc */
            int h, hs, es;
            float pr, ld, pv;
            int n = sscanf(params, "%d,%f,%f,%f,%d,%d", 
                          &h, &pr, &ld, &pv, &hs, &es);
            if (n >= 6) {
                current_hour = h;
                current_price = pr;
                current_load = ld;
                current_pv = pv;
                current_home_soc = hs;
                current_ev_soc = es;
                
                /* 根据PV出力调整电机转速 */
                /* 假设PV最大3.5kW映射到100% */
                int motor_speed = (int)(pv / 3.5f * 100.0f);
                set_motor_speed(motor_speed);
                
                display_update();
            }
            
        } else if (strcmp(cmd_type, "LED") == 0) {
            /* 格式: color,semantic */
            char color[16], semantic[32];
            int n = sscanf(params, "%[^,],%s", color, semantic);
            if (n >= 1) {
                strncpy(current_led_color, color, sizeof(current_led_color) - 1);
                if (n >= 2) {
                    strncpy(current_semantic, semantic, sizeof(current_semantic) - 1);
                }
                set_led_color(color);
                display_update();
            }
            
        } else if (strcmp(cmd_type, "RESET") == 0) {
            current_hour = 0;
            current_home_soc = 50;
            current_ev_soc = 50;
            set_motor_speed(0);
            display_update();
        }
    }
}

/* ================================================================
 * E5屏幕显示更新（通过UART透传, E5通过触控供电二合一线连接）
 * ================================================================ */
static void display_update(void)
{
    /* 
     * E5是8寸触控屏，通过HDMI/触控线连接PC时
     * 可以直接在PC上显示GUI
     * 
     * 但如果E5通过U2P的触控接口连接，则需要发送显示指令
     * 通过U2P的触控接口协议驱动
     * 
     * 简化方案：将状态通过UART发送到PC，由PC端的GUI显示
     */
    char msg[128];
    snprintf(msg, sizeof(msg), 
             "DISPLAY:场景=%s,策略=%s,时刻=%02d:00,"
             "电价=%.2f,负载=%.1f,光伏=%.1f,"
             "家SOC=%d%%,EV SOC=%d%%,LED=%s",
             current_scene, current_strategy, current_hour,
             (double)current_price, (double)current_load, (double)current_pv,
             current_home_soc, current_ev_soc, current_led_color);
    uart_send_string(msg);
}

/* ================================================================
 * 毫秒延时（简单循环延时，实际应使用定时器）
 * ================================================================ */
static void delay_ms(uint32_t ms)
{
    for (uint32_t i = 0; i < ms * 1000; i++) {
        __NOP();
    }
}

/* ================================================================
 * 主函数
 * ================================================================ */
int main(void)
{
    system_init();
    uart_init();
    pwm_init();
    led_matrix_init();
    
    uart_send_string("SYS:READY");
    uart_send_string("SYS:AIoT Energy Demo v1.0");
    
    while (1) {
        /* 主循环 - 等待串口中断触发 */
        __WFI();  /* 等待中断，降低功耗 */
    }
}
