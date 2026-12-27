cmake_minimum_required(VERSION 3.0.2)
project(camera_fault_injector)

add_compile_options(-std=c++14 -Wall -Wextra -Wpedantic)

find_package(catkin REQUIRED COMPONENTS
  roscpp
  sensor_msgs
)

catkin_package(
  CATKIN_DEPENDS roscpp sensor_msgs
)

include_directories(
  ${catkin_INCLUDE_DIRS}
)

add_executable(camera_fault_injector_node
  src/camera_fault_injector_node.cpp
)

target_link_libraries(camera_fault_injector_node
  ${catkin_LIBRARIES}
)

install(TARGETS camera_fault_injector_node
  RUNTIME DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)

install(DIRECTORY launch config
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
)
