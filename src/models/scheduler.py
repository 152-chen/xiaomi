import datetime
import json
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class Appliance:
    def __init__(self, device_id, name, is_essential, default_power, status="OFF"):
        self.device_id = device_id
        self.name = name
        self.is_essential = is_essential
        self.default_power = default_power
        self.status = status

    def turn_on(self):
        if self.status != "ON":
            self.status = "ON"
            logging.info(f"🟢 开启电器: {self.name} (ID: {self.device_id})")

    def turn_off(self):
        if self.status != "OFF":
            self.status = "OFF"
            logging.info(f"🔴 关闭电器: {self.name} (ID: {self.device_id})")

    def to_dict(self):
        return {
            "device_id": self.device_id,
            "name": self.name,
            "is_essential": self.is_essential,
            "status": self.status
        }

class HomeEnvironment:
    def __init__(self):
        # 预设家庭设备
        self.devices = {
            "refrigerator_1": Appliance("refrigerator_1", "双开门冰箱", is_essential=True, default_power=0.5, status="ON"),
            "router_1": Appliance("router_1", "家庭路由器", is_essential=True, default_power=0.02, status="ON"),
            "living_room_light": Appliance("living_room_light", "客厅吸顶灯", is_essential=False, default_power=0.1),
            "bedroom_light": Appliance("bedroom_light", "卧室台灯", is_essential=False, default_power=0.03),
            "ac_1": Appliance("ac_1", "主卧空调", is_essential=False, default_power=1.5),
            "tv_1": Appliance("tv_1", "客厅电视", is_essential=False, default_power=0.2),
            "water_heater": Appliance("water_heater", "电热水器", is_essential=False, default_power=2.0)
        }
        
        # 用户状态：HOME (在家), AWAY (离家), RETURNING (正在回家), NOT_RETURNING (今日不归)
        self.user_presence = "HOME"
        # 用户距离家的距离 (km)
        self.distance_to_home = 0.0

    def update_gps_location(self, distance_km):
        self.distance_to_home = distance_km
        logging.info(f"📍 收到GPS定位更新，距离家: {distance_km} km")
        
        # 简单的回家判定逻辑：如果距离小于5km，且之前是AWAY，则认为是RETURNING
        if distance_km <= 5.0 and self.user_presence == "AWAY":
            logging.info("🚶 检测到主人正在回家途中！")
            self.set_user_presence("RETURNING")
        elif distance_km <= 0.1:
            self.set_user_presence("HOME")
        elif distance_km > 5.0 and self.user_presence in ["HOME", "RETURNING"]:
            self.set_user_presence("AWAY")

    def handle_voice_command(self, command_text):
        logging.info(f"🎤 收到语音指令: '{command_text}'")
        if "不回" in command_text:
            self.set_user_presence("NOT_RETURNING")
            return "收到，已将家里设置为勿扰/离家模式，非必要电器将全部关闭。"
        elif "我回来了" in command_text:
            self.set_user_presence("HOME")
            return "欢迎回家！已为您恢复正常居家模式。"
        return "未能识别指令意图"

    def set_user_presence(self, status):
        if self.user_presence != status:
            logging.info(f"👤 用户状态变更: {self.user_presence} -> {status}")
            self.user_presence = status
            self.execute_scheduling()

    def execute_scheduling(self):
        logging.info("⚙️ 开始执行设备智能调度...")
        
        if self.user_presence == "NOT_RETURNING" or self.user_presence == "AWAY":
            # 不回家或离家模式：关闭所有非必要电器
            for dev_id, device in self.devices.items():
                if not device.is_essential:
                    device.turn_off()
                else:
                    # 确保关键电器开启
                    device.turn_on()
        
        elif self.user_presence == "RETURNING":
            # 正在回家模式：提前开启空调、热水器等，关闭电灯（等回家再开）
            for dev_id, device in self.devices.items():
                if device.name == "主卧空调" or device.name == "电热水器":
                    device.turn_on()
                    logging.info(f"✨ 提前为主人准备: {device.name}")
                elif not device.is_essential:
                    device.turn_off()
                    
        elif self.user_presence == "HOME":
            # 在家模式：依据预测学习模型或常规模式
            # 这里可以接入 behavior_predictor 预测本时段用户需要开什么灯等
            # 演示环境下，假设天黑(模拟逻辑)，打开客厅灯
            hour = datetime.datetime.now().hour
            for dev_id, device in self.devices.items():
                if device.name == "客厅吸顶灯" and (hour >= 18 or hour <= 6):
                    device.turn_on()
                if device.name == "主卧空调":
                    # 到家了，如果是夏天，保持开启，这里简化处理
                    device.turn_on()
        
        self.print_status()

    def print_status(self):
        logging.info("--- 当前全屋设备状态 ---")
        for dev_id, device in self.devices.items():
            state = "🟢 开" if device.status == "ON" else "⚪ 关"
            essential = "⭐[必备]" if device.is_essential else "  [可选]"
            logging.info(f"  {state} | {essential} | {device.name}")
        logging.info("------------------------\n")

# 测试模拟运行
if __name__ == "__main__":
    home = HomeEnvironment()
    
    print("\n[场景1: 早上主人离家去上班]")
    home.update_gps_location(10.5)  # 离家10.5km，变为AWAY
    
    print("\n[场景2: 下班途中，距离家4公里]")
    home.update_gps_location(4.0)   # 距离<5km，变为RETURNING，提前开空调和热水器
    
    print("\n[场景3: 突发加班，晚上跟小爱同学说今天不回去了]")
    response = home.handle_voice_command("小爱同学，我今天不回家了")
    print(f"小爱回答: {response}")
    
    print("\n[场景4: 第二天中午主人回家了]")
    home.update_gps_location(0.05)  # 到家了
