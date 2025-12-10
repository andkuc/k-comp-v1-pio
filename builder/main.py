# --- Custom Imports and MCP2221a Reset Logic ---
import sys
import time
import subprocess
import os

from os.path import join
from time import sleep
from SCons.Script import (
    ARGUMENTS,
    COMMAND_LINE_TARGETS,
    AlwaysBuild,
    Builder,
    Default,
    DefaultEnvironment,
)
from platformio.public import list_serial_ports

# --- Constants for MCP2221a ---
VVID = 0x04D8
PPID = 0x00DD
GP3_INDEX = 12 

def install_package(package):
    """Installs required Python packages using pip."""
    print(f"Installing dependency: {package}...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", package])
        return True
    except subprocess.CalledProcessError:
        sys.stderr.write(f"Error: Failed to install {package}.\n")
        return False

def ensure_package(import_name, install_name):
    """
    Checks if a library is already installed by attempting to import it.
    Only attempts installation if the import fails.
    """
    try:
        __import__(import_name)
        return True
    except ImportError:
        # Import failed, so the package is missing. Install it now.
        return install_package(install_name)

def reset_mcp2221_pulse():
    """Performs the reset pulse (GP3 Low, then High-Z/Input) using EasyMCP2221."""
    
    # 1. Check for 'hidapi' (Import name: 'hid')
    if not ensure_package("hid", "hidapi"):
        sys.stderr.write("Error: Could not ensure 'hidapi' dependency.\n")
        return False

    # 2. Check for 'EasyMCP2221' (Import name: 'EasyMCP2221')
    if not ensure_package("EasyMCP2221", "EasyMCP2221"):
        sys.stderr.write("Error: Could not ensure 'EasyMCP2221' library.\n")
        return False

    # Now we can safely import the Device class
    try:
        from EasyMCP2221 import Device
    except ImportError:
        sys.stderr.write("Error: Libraries installed but import failed.\n")
        return False

    print("Looking for MCP2221a to trigger reset...")
    
    try:
        # Connect to device (Defaults to VID 0x04D8, PID 0x00DD)
        mcp = Device(VID=VVID, PID=PPID)
        
        print("MCP2221a found. Triggering reset pulse...")

        # --- STEP 1: Assert Reset (Drive Low) ---
        # Configure GP3 as Output
        mcp.set_pin_function(gp3="GPIO_OUT")
        # Drive GP3 Low (0)
        mcp.GPIO_write(gp3 = False)

        # Hold reset
        time.sleep(0.1) 

        # --- STEP 2: Release Reset (Drive High) ---
        # Drive GP3 Low (1)
        mcp.GPIO_write(gp3 = True)

        print("Reset pulse complete.")
        return True

    except Exception as e:
        print(f"ERROR: Failed to communicate with MCP2221a: {e}")
        print("Reset failed.")
        return False

# SCons Action Wrapper
def RunMcp2221Reset(target, source, env):
    """SCons wrapper to execute the reset pulse as a defined step."""
    if not reset_mcp2221_pulse():
        print("WARNING: MCP2221a reset pulse failed. Upload may fail.")
        

# --- User-Provided PlatformIO BeforeUpload Hook (Modified) ---
# This hook now runs fully to detect the port, regardless of the protocol.

def BeforeUpload(target, source, env):  # pylint: disable=W0613,W0621
    upload_options = {}
    if "BOARD" in env:
        upload_options = env.BoardConfig().get("upload", {})

    upload_protocol = env.subst("$UPLOAD_PROTOCOL")

    # Deprecated: compatibility with old projects. Use `program` instead
    if "usb" in upload_protocol:
        upload_options["require_upload_port"] = False
        env.Replace(UPLOAD_SPEED=None)

    if env.subst("$UPLOAD_SPEED"):
        env.Append(UPLOADERFLAGS=["-b", "$UPLOAD_SPEED"])

    # extra upload flags
    if "extra_flags" in upload_options:
        env.Append(UPLOADERFLAGS=upload_options.get("extra_flags"))

    # disable erasing by default
    env.Append(UPLOADERFLAGS=["-D"])

    if upload_options and not upload_options.get("require_upload_port", False):
        return

    env.AutodetectUploadPort()
    env.Append(UPLOADERFLAGS=["-P", "$UPLOAD_PORT"])

    
    if not upload_options.get("disable_flushing", False) and not env.get(
            "UPLOAD_PORT", ""
    ).startswith("net:"):
        env.FlushSerialBuffer("$UPLOAD_PORT")

    before_ports = list_serial_ports()

    if upload_options.get("use_1200bps_touch", False):
        env.TouchSerialPort("$UPLOAD_PORT", 1200)

    if upload_options.get("wait_for_upload_port", False):
        env.Replace(UPLOAD_PORT=env.WaitForNewSerialPort(before_ports))


env = DefaultEnvironment()

# 1. Get the absolute path to your platform's root directory
platform = env.PioPlatform()
platform_dir = platform.get_dir()

# 2. Define your libraries folder (e.g., 'kcomp-platform/libraries')
#    This folder should contain subfolders for each library (e.g., 'libraries/kcomp_hal')
custom_lib_path = os.path.join(platform_dir, "libraries")

# 3. Prepend this path to the LDF's search list
#    We use Prepend to ensure your platform libs take precedence over default ones
#    Note: We access the internal dictionary key used by PlatformIO
env.Prepend(LIBSOURCE_DIRS=[custom_lib_path])

env.Replace(
    AR="avr-gcc-ar",
    AS="avr-as",
    CC="avr-gcc",
    GDB="avr-gdb",
    CXX="avr-g++",
    OBJCOPY="avr-objcopy",
    RANLIB="avr-gcc-ranlib",
    SIZETOOL="avr-size",
    ARFLAGS=["rc"],
    SIZEPROGREGEXP=r"^(?:\.text|\.data|\.bootloader)\s+(\d+).*",
    SIZEDATAREGEXP=r"^(?:\.data|\.bss|\.noinit)\s+(\d+).*",
    SIZECHECKCMD="$SIZETOOL -A -d $SOURCES",
    SIZEPRINTCMD="$SIZETOOL --mcu=$BOARD_MCU -C -d $SOURCES",
    PROGSUFFIX=".elf",
)

env.Append(
    BUILDERS=dict(
        ElfToEep=Builder(
            action=env.VerboseAction(
                " ".join(
                    [
                        "$OBJCOPY",
                        "-O",
                        "ihex",
                        "-j",
                        ".eeprom",
                        '--set-section-flags=.eeprom="alloc,load"',
                        "--no-change-warnings",
                        "--change-section-lma",
                        ".eeprom=0",
                        "$SOURCES",
                        "$TARGET",
                    ]
                ),
                "Building $TARGET",
            ),
            suffix=".eep",
        ),
        ElfToHex=Builder(
            action=env.VerboseAction(
                " ".join(
                    ["$OBJCOPY", "-O", "ihex", "-R", ".eeprom", "$SOURCES", "$TARGET"]
                ),
                "Building $TARGET",
            ),
            suffix=".hex",
        ),
    )
)

# Allow user to override via pre:script
if env.get("PROGNAME", "program") == "program":
    env.Replace(PROGNAME="firmware")

if not env.get("PIOFRAMEWORK"):
    env.SConscript("frameworks/_bare.py", exports="env")

#
# Target: Build executable and linkable firmware
#

target_elf = None
if "nobuild" in COMMAND_LINE_TARGETS:
    target_elf = join("$BUILD_DIR", "${PROGNAME}.elf")
    target_firm = join("$BUILD_DIR", "${PROGNAME}.hex")
else:
    target_elf = env.BuildProgram()
    target_firm = env.ElfToHex(join("$BUILD_DIR", "${PROGNAME}"), target_elf)
    env.Depends(target_firm, "checkprogsize")

AlwaysBuild(env.Alias("nobuild", target_firm))
target_buildprog = env.Alias("buildprog", target_firm, target_firm)

#
# Target: Print binary size
#

target_size = env.AddPlatformTarget(
    "size",
    target_elf,
    env.VerboseAction("$SIZEPRINTCMD", "Calculating size $SOURCE"),
    "Program Size",
    "Calculate program size",
)

#
# Target: Upload by default .hex file
#

upload_protocol = env.subst("$UPLOAD_PROTOCOL")

if upload_protocol == "micronucleus":
    env.Replace(
        UPLOADER="micronucleus",
        UPLOADERFLAGS=[
            "--no-ansi",
            "--run",
            "--timeout",
            "60"
        ],
        UPLOADCMD="$UPLOADER $UPLOADERFLAGS $SOURCES",
    )
    upload_actions = [env.VerboseAction("$UPLOADCMD", "Uploading $SOURCE")]

elif upload_protocol == "custom":
    upload_actions = [env.VerboseAction("$UPLOADCMD", "Uploading $SOURCE")]

else:
    # This block handles all standard protocols (arduino, stk500, etc.)
    env.Replace(
        UPLOADER="avrdude",
        UPLOADERFLAGS=[
            "-p",
            "$BOARD_MCU",
            "-C",
            join(
                env.PioPlatform().get_package_dir("tool-avrdude") or "", "avrdude.conf"
            ),
            "-c",
            "$UPLOAD_PROTOCOL",
        ],
        UPLOADCMD="$UPLOADER $UPLOADERFLAGS -U flash:w:$SOURCES:i",
        UPLOADEEPCMD="$UPLOADER $UPLOADERFLAGS -U eeprom:w:$SOURCES:i",
    )

    if upload_protocol == "urclock":
        env.Append(UPLOADERFLAGS=["-xnometadata"])

    if int(ARGUMENTS.get("PIOVERBOSE", 0)):
        env.Prepend(UPLOADERFLAGS=["-v"])

    # --- Standard upload actions definition ---
    upload_actions = [
        # Action 1: Runs BeforeUpload (port detection)
        env.VerboseAction(BeforeUpload, "Looking for upload port..."), 
        env.VerboseAction(RunMcp2221Reset, "Executing custom MCP2221a HID reset..."),
        # Action 2: The core upload command
        env.VerboseAction("$UPLOADCMD", "Uploading $SOURCE"), 
    ]
    
    # >>> START MCP2221a INTEGRATION AS A SEPARATE STEP <<<
    # if upload_protocol == "mcp2221_reset":
        # Insert the custom reset action (RunMcp2221Reset) at index 1,
        # putting it between BeforeUpload (0) and $UPLOADCMD (2).
    #    upload_actions.insert(1, env.VerboseAction(RunMcp2221Reset, "Executing custom MCP2221a HID reset..."))
    # >>> END MCP2221a INTEGRATION AS A SEPARATE STEP <<<


env.AddPlatformTarget("upload", target_firm, upload_actions, "Upload")

#
# Target: Upload EEPROM data (from EEMEM directive)
#

env.AddPlatformTarget(
    "uploadeep",
    join("$BUILD_DIR", "${PROGNAME}.eep")
    if "nobuild" in COMMAND_LINE_TARGETS
    else env.ElfToEep(target_elf),
    [
        env.VerboseAction(BeforeUpload, "Looking for upload port..."),
        env.VerboseAction(RunMcp2221Reset, "Executing custom MCP2221a HID reset..."),
        env.VerboseAction("$UPLOADEEPCMD", "Uploading $SOURCE"),
    ],
    "Upload EEPROM",
)

#
# Deprecated target: Upload firmware using external programmer
#

if "program" in COMMAND_LINE_TARGETS:
    sys.stderr.write(
        "Error: The `program` target is deprecated. To use a programmer for uploading "
        "firmware specify custom `upload_command`.\n"
        "More information: https://docs.platformio.org/en/latest/platforms/"
        "atmelavr.html#upload-using-programmer\n")
    env.Exit(1)

#
# Target: Setup fuses
#

fuses_action = None
if "fuses" in COMMAND_LINE_TARGETS:
    fuses_action = env.SConscript("fuses.py", exports="env")
env.AddPlatformTarget("fuses", None, fuses_action, "Set Fuses")

#
# Target: Upload bootloader
#

bootloader_actions = None
if "bootloader" in COMMAND_LINE_TARGETS:
    bootloader_actions = env.SConscript("bootloader.py", exports="env")
env.AddPlatformTarget("bootloader", None, bootloader_actions, "Burn Bootloader")

#
# Setup default targets
#

Default([target_buildprog, target_size])