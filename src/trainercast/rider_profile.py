import math
import random
import time
from dataclasses import dataclass


def clamp(value, low, high):
  return max(low, min(high, value))


def approach(current, target, rate):
  return current + (target - current) * clamp(rate, 0.0, 1.0)


@dataclass(frozen=True)
class RiderProfileConfig:
  name: str = "default-average-rider"
  ftp_watts: int = 220
  resting_heart_rate: int = 60
  threshold_heart_rate: int = 172
  max_heart_rate: int = 188
  power_response_seconds: float = 4.0
  cadence_response_seconds: float = 5.0
  heart_rate_response_seconds: float = 42.0
  power_variability_watts: float = 3.0
  cadence_variability_rpm: float = 1.2
  heart_rate_variability_bpm: float = 0.7


DEFAULT_RIDER_PROFILE = RiderProfileConfig()


class RiderProfile:
  def __init__(self, config=DEFAULT_RIDER_PROFILE, seed=None):
    self.config = config
    self.random = random.Random(seed)
    self.last_update_at = None
    self.power_phase = self.random.uniform(0, math.tau)
    self.cadence_phase = self.random.uniform(0, math.tau)
    self.heart_rate_phase = self.random.uniform(0, math.tau)

  def update(self, state, now=None):
    now = time.time() if now is None else now
    dt = 0.25 if self.last_update_at is None else max(0.05, now - self.last_update_at)
    self.last_update_at = now

    grade = float(getattr(state, "actual_grade", 0.0))
    target_power = getattr(state, "target_power", state.power)
    target_cadence = getattr(state, "target_cadence", state.cadence)

    terrain_power = self.terrain_power_bias(grade)
    terrain_cadence = self.terrain_cadence_bias(grade)
    physiological_power = clamp(target_power + terrain_power, 0, 4093)
    physiological_cadence = clamp(target_cadence + terrain_cadence, 0, 253)
    target_heart_rate = getattr(state, "target_heart_rate", state.heart_rate)
    manual_heart_rate_bias = target_heart_rate - 120
    physiological_heart_rate = clamp(
      self.heart_rate_target(physiological_power, grade) + manual_heart_rate_bias,
      self.config.resting_heart_rate,
      self.config.max_heart_rate,
    )

    power_rate = dt / max(dt, self.config.power_response_seconds)
    cadence_rate = dt / max(dt, self.config.cadence_response_seconds)
    heart_rate_rate = dt / max(dt, self.config.heart_rate_response_seconds)

    power = approach(state.power, physiological_power, power_rate)
    cadence = approach(state.cadence, physiological_cadence, cadence_rate)
    heart_rate = approach(state.heart_rate, physiological_heart_rate, heart_rate_rate)

    state.power = int(round(clamp(power + self.power_variation(now), 0, 4093)))
    state.cadence = int(round(clamp(cadence + self.cadence_variation(now), 0, 253)))
    state.heart_rate = int(round(clamp(heart_rate + self.heart_rate_variation(now), 0, 255)))

  def terrain_power_bias(self, grade):
    if grade > 0:
      return min(85.0, grade * 5.5)
    if grade < -2.0:
      return max(-90.0, grade * 9.0)
    if grade < 0:
      return grade * 3.0
    return 0.0

  def terrain_cadence_bias(self, grade):
    if grade > 0:
      return -min(18.0, grade * 1.8)
    if grade < -3.0:
      return -min(16.0, abs(grade) * 1.6)
    if grade < 0:
      return min(5.0, abs(grade) * 1.2)
    return 0.0

  def heart_rate_target(self, power, grade):
    config = self.config
    ftp_ratio = clamp(power / float(config.ftp_watts), 0.0, 1.4)
    climb_load = max(0.0, grade) * 0.015
    descent_recovery = min(0.18, abs(min(0.0, grade)) * 0.018)
    effort = clamp(ftp_ratio + climb_load - descent_recovery, 0.0, 1.35)
    reserve = config.threshold_heart_rate - config.resting_heart_rate
    target = config.resting_heart_rate + reserve * (effort ** 1.25)
    return clamp(target, config.resting_heart_rate, config.max_heart_rate)

  def power_variation(self, now):
    breathing = math.sin(now * 0.55 + self.power_phase) * self.config.power_variability_watts
    stroke = math.sin(now * 5.2 + self.power_phase) * self.config.power_variability_watts * 0.45
    jitter = self.random.uniform(-1.0, 1.0) * self.config.power_variability_watts * 0.35
    return breathing + stroke + jitter

  def cadence_variation(self, now):
    rhythm = math.sin(now * 0.8 + self.cadence_phase) * self.config.cadence_variability_rpm
    jitter = self.random.uniform(-0.5, 0.5) * self.config.cadence_variability_rpm
    return rhythm + jitter

  def heart_rate_variation(self, now):
    breathing = math.sin(now * 0.25 + self.heart_rate_phase) * self.config.heart_rate_variability_bpm
    jitter = self.random.uniform(-0.5, 0.5) * self.config.heart_rate_variability_bpm
    return breathing + jitter


def create_default_profile(seed=None):
  return RiderProfile(DEFAULT_RIDER_PROFILE, seed=seed)
