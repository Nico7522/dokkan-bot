import argparse
import io
import json
import math
import os
import sys
import time

import adbutils
import cv2
import numpy as np

# Resolution the templates were captured at
BASE_X = 720
BASE_Y = 1520

# Actions that are only triggered for a specific difficulty
LEVELS = {
    1: ('hard_level', 'hard_level_s'),
    2: ('z-hard_level', 'z-hard_level_s'),
    3: ('super_level', 'super_level_s'),
    4: ('super2_level',),
    5: ('super3_level',),
}

# Actions handled explicitly in the main loop (not in the generic pass)
PRIORITY_ACTIONS = ('friend_request', 'confirm_completion')

# Every level template is excluded from the generic pass, so only the
# selected difficulty is ever tapped
EXCLUSION_LIST = set(PRIORITY_ACTIONS) | {name for names in LEVELS.values() for name in names}

# Actions that mark a cleared level
SUCCESS_ACTIONS = ('next_level', 'next_level_fr', 'attempt_again')

device = None
width_ratio = 1.0
height_ratio = 1.0
succ = 0
threshold = 0.81
# Output function, replaced by the GUI to show messages in its window
log = print
# Rewrite the last lines in place (terminal only)
live_terminal = True


def threshold_type(value):
    try:
        value = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid float value: '{value}'")
    if not 0.0 <= value <= 1.0:
        raise argparse.ArgumentTypeError(f"threshold must be between 0 and 1, got {value}")
    return value


def parse_arguments():
    parser = argparse.ArgumentParser(
        description='Dokkan automation script. Farms Dokkan indefinetly on an Android device via ADB and OpenCV.'
    )
    parser.add_argument(
        '-d', '--difficulty',
        type=int,
        choices=range(0, 6),
        default=3,
        help='Select difficulty level (0: EZA, 1: Hard, 2: Z-Hard, 3: Super, 4: Super2, 5: Super3).'
    )
    parser.add_argument(
        '-s', '--successes',
        type=int,
        default=9999999,
        help='How often the level should be cleared'
    )
    parser.add_argument(
        '-t', '--threshold',
        type=threshold_type,
        default=0.81,
        help='Minimum match score between 0 and 1 for a template to be considered found (default: 0.81).'
    )
    parser.add_argument(
        '-c', '--config',
        type=str,
        default='actions_config.json',
        help='Path to the configuration file (JSON).'
    )

    return parser.parse_args()


def parse_screen_size(wm_size_output):
    """Parse `wm size` output. Prefers the override size when one is set."""
    sizes = {}
    for line in wm_size_output.splitlines():
        if ':' in line:
            label, value = line.split(':', 1)
            sizes[label.strip().lower()] = value.strip()
    resolution = sizes.get('override size') or sizes.get('physical size')
    if not resolution:
        raise RuntimeError(f"Could not read the screen size from 'wm size': {wm_size_output!r}")
    width, height = resolution.split('x')
    return int(width), int(height)


def adb_client():
    # adbutils starts its bundled adb server if none is running
    return adbutils.AdbClient(host="127.0.0.1", port=5037)


def list_devices():
    """Return the serials of the connected devices/emulators."""
    return [d.serial for d in adb_client().device_list()]


def connect_device(serial=None):
    global device, width_ratio, height_ratio
    try:
        device = adb_client().device(serial)
        width, height = parse_screen_size(device.shell("wm size"))
    except adbutils.AdbError as e:
        raise RuntimeError(
            f"Could not connect to a device: {e}\nCheck that your device or emulator is running with ADB enabled."
        )

    width_ratio = width / BASE_X
    height_ratio = height / BASE_Y

    overall_scale_ratio = math.hypot(width, height) / math.hypot(BASE_X, BASE_Y)
    log(f"screen resolution: {width}x{height}")
    log(f"screen scale ratio: {overall_scale_ratio}\n\n")
    if (width, height) != (BASE_X, BASE_Y):
        log(f"Warning: templates were made for {BASE_X}x{BASE_Y}, detection may be less reliable.")


def take_screenshot():
    try:
        # Execute the screencap command and capture the output
        result = device.shell("screencap -p", stream=True)

        if result is None:
            raise RuntimeError("Failed to execute screencap command.")

        # Read the screenshot data in chunks
        image_bytes = bytearray()
        chunk_size = 4096  # Adjust chunk size if needed
        while True:
            chunk = result.read(chunk_size)
            if not chunk:
                break
            image_bytes.extend(chunk)

        return io.BytesIO(image_bytes)

    except Exception as e:
        log(f"Error taking screenshot: {e}")
        return None


def load_image(image_bytes, flags=cv2.IMREAD_GRAYSCALE):
    # Load the image from the byte stream
    img = cv2.imdecode(np.frombuffer(image_bytes.read(), np.uint8), flags)
    if img is None:
        raise ValueError("Image could not be loaded.")
    return img


def resize_image(image):
    original_height, original_width = image.shape[:2]
    new_width = int(original_width * width_ratio)
    new_height = int(original_height * height_ratio)
    return cv2.resize(image, (new_width, new_height), interpolation=cv2.INTER_LANCZOS4)


def clear_last_line():
    # Move the cursor up one line
    sys.stdout.write('\033[A')
    # Clear the line
    sys.stdout.write('\033[K')
    sys.stdout.flush()


def find_template(screenshot_gray, template_gray):
    # Both images are already grayscale and the template is already scaled
    result = cv2.matchTemplate(screenshot_gray, template_gray, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(result)

    # Return the location if the match value exceeds the threshold
    return max_loc if max_val > threshold else None


def tap(x, y):
    device.shell(f"input tap {x} {y}")


def perform_action(screenshot, template, action_name, last_performed, timeout=10):
    global succ
    current_time = time.time()
    # Check if the action was recently performed and should be skipped
    if action_name in last_performed and current_time - last_performed[action_name] < timeout:
        return False

    location = find_template(screenshot, template)
    if not location:
        return False

    # Tap the center of the matched (already scaled) template
    tap_x = int(location[0] + template.shape[1] / 2)
    tap_y = int(location[1] + template.shape[0] / 2)
    tap(tap_x, tap_y)

    if action_name in SUCCESS_ACTIONS:
        succ += 1

    if live_terminal:
        clear_last_line()
        clear_last_line()
    log(f"Found {action_name} at location: ({location[0]}, {location[1]}) scaled coordinates: ({tap_x}, {tap_y})")
    log(f"successes:{succ}")

    last_performed[action_name] = current_time
    return True


def load_actions_from_config(config_path):
    """Load every template once, converted to grayscale and scaled to the device resolution."""
    with open(config_path, 'r') as file:
        config = json.load(file)

    # Template paths are relative to the config file, not the current directory
    config_dir = os.path.dirname(os.path.abspath(config_path))
    actions = {}
    for action_name, template_path in config['actions'].items():
        full_path = os.path.join(config_dir, template_path)
        with open(full_path, 'rb') as template_file:
            actions[action_name] = resize_image(load_image(template_file))
    return actions


def handle_difficulty(difficulty, screenshot, actions, last_performed):
    for level in LEVELS.get(difficulty, ()):
        if perform_action(screenshot, actions[level], level, last_performed):
            return


def run_bot(difficulty=3, successes=9999999, match_threshold=0.81, config='actions_config.json',
            serial=None, stop_event=None):
    """Farm until `successes` levels are cleared or `stop_event` is set."""
    global threshold, succ
    threshold = match_threshold
    succ = 0
    connect_device(serial)

    script_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(script_dir, config)

    actions = load_actions_from_config(config_path)
    last_performed = {}

    while succ < successes and not (stop_event and stop_event.is_set()):
        image_bytes = take_screenshot()
        if image_bytes is None:
            time.sleep(1)
            continue
        try:
            screenshot = load_image(image_bytes)
        except ValueError as e:
            log(f"Error decoding screenshot: {e}")
            continue

        handle_difficulty(difficulty, screenshot, actions, last_performed)

        # Higher priority actions
        if perform_action(screenshot, actions['friend_request'], 'friend_request', last_performed):
            continue

        for action_name, template in actions.items():
            if action_name not in EXCLUSION_LIST:
                if perform_action(screenshot, template, action_name, last_performed):
                    break

        if perform_action(screenshot, actions['confirm_completion'], 'confirm_completion', last_performed):
            continue


def main():
    args = parse_arguments()
    try:
        run_bot(args.difficulty, args.successes, args.threshold, args.config)
    except RuntimeError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
