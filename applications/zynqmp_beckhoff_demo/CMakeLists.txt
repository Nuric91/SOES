
# US-ZBD-02: generate a preconfigured SII (slave EEPROM) image from slave.xml so
# the device runs from a baked-in EEPROM instead of the platform EEPROM.
option (ZBD_SII_EMULATION
  "Embed and emulate the preconfigured SII image (Mode A). OFF builds only the .bin (Mode B)."
  ON)

find_package (Python3 REQUIRED COMPONENTS Interpreter)

set (SII_GEN ${SOES_SOURCE_DIR}/tools/gen_sii.py)
set (SII_XML ${CMAKE_CURRENT_SOURCE_DIR}/slave.xml)
set (SII_C   ${CMAKE_CURRENT_BINARY_DIR}/sii_eeprom.c)
set (SII_H   ${CMAKE_CURRENT_BINARY_DIR}/sii_eeprom.h)
set (SII_BIN ${CMAKE_CURRENT_BINARY_DIR}/sii_eeprom.bin)

# Regenerate the SII whenever slave.xml or the generator changes.
add_custom_command (
  OUTPUT  ${SII_C} ${SII_H} ${SII_BIN}
  COMMAND ${Python3_EXECUTABLE} ${SII_GEN} ${SII_XML}
          --c ${SII_C} --h ${SII_H} --bin ${SII_BIN} --var sii_eeprom --strict
  DEPENDS ${SII_XML} ${SII_GEN}
  COMMENT "Generating preconfigured SII EEPROM from slave.xml"
  VERBATIM)

if (ZBD_SII_EMULATION)
  # Mode A: link the embedded SII image and emulate it via esc_hw_eep.c.
  add_executable (zynqmp_beckhoff_demo
    main.c
    slave_objectlist.c
    ${SII_C}
    )
  target_include_directories (zynqmp_beckhoff_demo PRIVATE ${CMAKE_CURRENT_BINARY_DIR})
  target_compile_definitions (zynqmp_beckhoff_demo PRIVATE ZBD_SII_EMULATION=1)
else ()
  # Mode B: build the .bin deliverable to flash a physical EEPROM; do not embed.
  add_executable (zynqmp_beckhoff_demo
    main.c
    slave_objectlist.c
    )
  add_custom_target (zynqmp_beckhoff_sii ALL DEPENDS ${SII_BIN})
endif ()

target_link_libraries (zynqmp_beckhoff_demo LINK_PUBLIC soes)
