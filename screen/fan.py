import os
import subprocess

FAN_QUIET_C = 55.00
FAN_FULL_C = 67.5
FAN_HOT_C = 80.0
FAN_COOL_C = 65.0
FAN_MIN_PWM = 45       # Minimum PWM to keep the fan spinning smoothly above 0
MAX_PWM_STEP = 6     # Max PWM change per apply_fan() call (prevents sudden revving)
TEMP_ALPHA = 0.0125   # 0..1: lower = smoother temperature averaging

_last_pwm = None
_smooth_temp = None
_warned = False
_hot_override = False


def _smooth_temperature(temp_c):
    global _smooth_temp
    if temp_c is None:
        return None
    if _smooth_temp is None:
        _smooth_temp = float(temp_c)
    else:
        _smooth_temp = (TEMP_ALPHA * float(temp_c)) + ((1.0 - TEMP_ALPHA) * _smooth_temp)
    return _smooth_temp


def fan_percent(temp_c):
    """Smoothly ramp from FAN_QUIET_C to FAN_FULL_C."""
    if temp_c is None:
        return None
    if temp_c <= FAN_QUIET_C:
        return 0.0
    if temp_c >= FAN_FULL_C:
        return 100.0
    return (temp_c - FAN_QUIET_C) * 100.0 / (FAN_FULL_C - FAN_QUIET_C)


def _hwmon():
    root = "/sys/class/hwmon"
    try:
        names = os.listdir(root)
    except OSError:
        return None
    for name in names:
        path = os.path.join(root, name)
        try:
            with open(os.path.join(path, "name"), encoding="ascii") as f:
                label = f.read().strip()
        except OSError:
            continue
        if label == "pwmfan":
            return path
    return None


def _write_int(path, value):
    text = str(int(value))
    try:
        with open(path, "w", encoding="ascii") as handle:
            handle.write(text)
        return True
    except OSError:
        pass
    try:
        result = subprocess.run(
            ["sudo", "-n", "tee", path],
            input=text + "\n",
            text=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        return result.returncode == 0
    except OSError:
        return False


def _slew_pwm(current_pwm, target_pwm, max_step=MAX_PWM_STEP):
    if current_pwm is None:
        return target_pwm
    diff = target_pwm - current_pwm
    if abs(diff) <= max_step:
        return target_pwm
    return current_pwm + (max_step if diff > 0 else -max_step)


def hot_override(temp_c):
    """At 80 C the fan stays at full speed until the Pi is back at 65 C."""
    global _hot_override
    if temp_c is None:
        return _hot_override
    if temp_c >= FAN_HOT_C:
        _hot_override = True
    elif temp_c <= FAN_COOL_C:
        _hot_override = False
    return _hot_override


def apply_fan(temp_c, quiet=False):
    """Drive PWM smoothly from a filtered temperature curve."""
    global _last_pwm, _warned
    hwmon = _hwmon()
    if hwmon is None:
        if not _warned:
            print("Fan PWM device not found.")
            _warned = True
        return None

    pwm_path = os.path.join(hwmon, "pwm1")
    try:
        current = int(open(pwm_path, encoding="ascii").read().strip())
    except (OSError, ValueError):
        current = _last_pwm

    cooling = hot_override(temp_c)
    if cooling:
        # Talking must not stop the fan while the Pi is still hot.
        target_pwm = 255
    elif quiet:
        target_pwm = 0
    else:
        filtered_temp = _smooth_temperature(temp_c)
        percent = fan_percent(filtered_temp)
        if percent is None:
            target_pwm = 125
        elif percent <= 0.0:
            target_pwm = 0
        else:
            scaled = int(round(max(0.0, min(100.0, percent)) * 255.0 / 100.0))
            target_pwm = max(FAN_MIN_PWM, scaled)

    if cooling:
        pwm = target_pwm
    else:
        pwm = _slew_pwm(current, target_pwm, MAX_PWM_STEP)

    if pwm == _last_pwm and current == pwm:
        return pwm * 100.0 / 255.0

    enable = os.path.join(hwmon, "pwm1_enable")
    if not _write_int(enable, 1) or not _write_int(pwm_path, pwm):
        if not _warned:
            print("Fan PWM could not be set.")
            _warned = True
        return None

    _last_pwm = pwm
    return pwm * 100.0 / 255.0


def release_fan():
    """Give the fan back to the Pi thermal governor."""
    global _last_pwm, _smooth_temp, _hot_override
    hwmon = _hwmon()
    _last_pwm = None
    _smooth_temp = None
    _hot_override = False
    if hwmon is None:
        return
    _write_int(os.path.join(hwmon, "pwm1_enable"), 2)