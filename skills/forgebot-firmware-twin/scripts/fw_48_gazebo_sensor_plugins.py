"""Stage 4.8: Gazebo Harmonic Sensor & Joint-State Plugin Injector."""

def build_gazebo_plugins_xml(robot_spec):
    return """  <!-- Stage 4.8: Gazebo Harmonic IMU & Joint State Plugins -->
  <gazebo reference="base_link">
    <sensor name="imu_sensor" type="imu">
      <always_on>1</always_on>
      <update_rate>100</update_rate>
      <topic>imu/data</topic>
    </sensor>
  </gazebo>"""
