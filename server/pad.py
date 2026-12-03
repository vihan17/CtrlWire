"""Maps phone input to a virtual Xbox 360 controller.

Uses ViGEmBus through the `vgamepad` package. When the driver or package is
missing the sink stays in dry-run mode so the UI and server still work.
"""

from __future__ import annotations

BUTTON_NAMES = {
    "a", "b", "x", "y",
    "lb", "rb", "back", "start",
    "dup", "ddown", "dleft", "dright",
}


def _clamp(value, lo=-1.0, hi=1.0):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 0.0
    return max(lo, min(hi, value))


def normalize(data):
    raw_buttons = data.get("buttons") or []
    if not isinstance(raw_buttons, list):
        raw_buttons = []
    buttons = sorted({b for b in raw_buttons if isinstance(b, str) and b in BUTTON_NAMES})
    return {
        "lx": _clamp(data.get("lx", 0)),
        "ly": _clamp(data.get("ly", 0)),
        "rx": _clamp(data.get("rx", 0)),
        "ry": _clamp(data.get("ry", 0)),
        "lt": _clamp(data.get("lt", 0), 0.0, 1.0),
        "rt": _clamp(data.get("rt", 0), 0.0, 1.0),
        "buttons": buttons,
    }


class GamepadSink:
    """Wraps vgamepad when available; otherwise runs in dry-run mode."""

    def __init__(self, force_dry=False):
        self.mode = "dry-run"
        self.detail = ""
        self.last_state = normalize({})
        self._pressed = set()
        self._vg = None
        self._gamepad = None
        self._buttons = {}

        if force_dry:
            self.detail = "Forced dry-run (test mode)"
            return

        try:
            import vgamepad as vg

            self._vg = vg
            self._gamepad = vg.VX360Gamepad()
            self._buttons = self._button_map(vg)
            self.mode = "live"
            self.detail = "Virtual Xbox 360 controller active"
        except Exception as exc:  # missing driver or package
            self.detail = f"{type(exc).__name__}: {exc}"

    @staticmethod
    def _button_map(vg):
        b = vg.XUSB_BUTTON
        return {
            "a": b.XUSB_GAMEPAD_A,
            "b": b.XUSB_GAMEPAD_B,
            "x": b.XUSB_GAMEPAD_X,
            "y": b.XUSB_GAMEPAD_Y,
            "lb": b.XUSB_GAMEPAD_LEFT_SHOULDER,
            "rb": b.XUSB_GAMEPAD_RIGHT_SHOULDER,
            "back": b.XUSB_GAMEPAD_BACK,
            "start": b.XUSB_GAMEPAD_START,
            "dup": b.XUSB_GAMEPAD_DPAD_UP,
            "ddown": b.XUSB_GAMEPAD_DPAD_DOWN,
            "dleft": b.XUSB_GAMEPAD_DPAD_LEFT,
            "dright": b.XUSB_GAMEPAD_DPAD_RIGHT,
        }

    def apply(self, data):
        state = normalize(data)
        self.last_state = state
        if self._gamepad is None:
            return

        g = self._gamepad
        g.left_joystick_float(x_value_float=state["lx"], y_value_float=state["ly"])
        g.right_joystick_float(x_value_float=state["rx"], y_value_float=state["ry"])
        g.left_trigger_float(value_float=state["lt"])
        g.right_trigger_float(value_float=state["rt"])

        desired = set(state["buttons"])
        for name in desired - self._pressed:
            g.press_button(button=self._buttons[name])
        for name in self._pressed - desired:
            g.release_button(button=self._buttons[name])
        self._pressed = desired
        g.update()

    def release_all(self):
        self.last_state = normalize({})
        if self._gamepad is None:
            return
        for name in self._pressed:
            self._gamepad.release_button(button=self._buttons[name])
        self._pressed.clear()
        self._gamepad.left_joystick_float(x_value_float=0.0, y_value_float=0.0)
        self._gamepad.right_joystick_float(x_value_float=0.0, y_value_float=0.0)
        self._gamepad.left_trigger_float(value_float=0.0)
        self._gamepad.right_trigger_float(value_float=0.0)
        self._gamepad.update()
