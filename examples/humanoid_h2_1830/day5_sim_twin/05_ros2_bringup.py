"""ForgeBot-OS Day 5 — ROS 2 Jazzy bring-up node (generated).

Subscribes to /joint_states, /imu and /battery and publishes a JSON
telemetry heartbeat on /forgebot/telemetry at 10 Hz.  Spec:
humanoid_h2_1830 (31-DOF humanoid, Day-2 URDF tree).
"""

import json

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import BatteryState, Imu, JointState
from std_msgs.msg import String

EXPECTED_JOINT_COUNT = 31


class ForgeBotBringup(Node):
    """Telemetry bridge between the sim/real robot and ROS 2 tools."""

    def __init__(self):
        super().__init__("forgebot_bringup")
        self._joint_names = []
        self._joint_positions = []
        self._imu_ok = False
        self._battery_pct = -1.0
        self._estop = False
        self._pub = self.create_publisher(String, "/forgebot/telemetry", 10)
        self.create_subscription(JointState, "/joint_states",
                                 self._on_joint_states, 10)
        self.create_subscription(Imu, "/imu", self._on_imu, 10)
        self.create_subscription(BatteryState, "/battery",
                                 self._on_battery, 10)
        self._heartbeat = self.create_timer(0.1, self._publish_heartbeat)

    def _on_joint_states(self, msg):
        self._joint_names = list(msg.name)
        self._joint_positions = [round(float(v), 6) for v in msg.position]

    def _on_imu(self, msg):
        self._imu_ok = True

    def _on_battery(self, msg):
        pct = float(msg.percentage)
        if pct == pct and 0.0 <= pct <= 1.0:  # reject NaN / out-of-range
            self._battery_pct = pct * 100.0

    def _publish_heartbeat(self):
        payload = {
            "node": self.get_name(),
            "joint_count": len(self._joint_names),
            "expected_joint_count": EXPECTED_JOINT_COUNT,
            "joint_names": self._joint_names,
            "imu_ok": self._imu_ok,
            "battery_pct": self._battery_pct,
            "estop": self._estop,
        }
        self._pub.publish(String(data=json.dumps(payload)))


def main(args=None):
    rclpy.init(args=args)
    node = ForgeBotBringup()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
