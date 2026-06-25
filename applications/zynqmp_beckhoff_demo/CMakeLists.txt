
add_executable (zynqmp_beckhoff_demo
  main.c
  slave_objectlist.c
  )
target_link_libraries (zynqmp_beckhoff_demo LINK_PUBLIC soes)
