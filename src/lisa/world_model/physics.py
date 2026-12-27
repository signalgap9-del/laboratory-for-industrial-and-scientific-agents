"""Deterministic ground-truth physics oracle: 2-DOF planar robotic manipulator.

Implements exact Lagrangian rigid-body dynamics for a two-link revolute arm
integrated with 4th-order Runge-Kutta (RK4):

    M(q) q_ddot + C(q, q_dot) q_dot + g(q) + b q_dot = tau

State vector: s = [q1, q2, dq1, dq2] in radians and rad/s.
Action vector: a = [tau1, tau2] in N*m (clamped to SafetyEnvelope.max_torque).

In zero-damping, zero-torque mode (b=0, tau=0), total mechanical energy
E = T(q, dq) + V(q) is an analytical conserved invariant used to self-verify
integrator accuracy.

Reference:
    Spong, Hutchinson, Vidyasagar, *Robot Modeling and Control* (2nd ed.),
    Ch. 6 (Euler-Lagrange Equations for Two-Link Planar Manipulator).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .types import Obstacle, SafetyEnvelope


@dataclass(frozen=True)
class PlanarArmConfig:
    """Physical parameters of the two-link planar manipulator."""

    l1: float = 0.55        # link 1 length (m)
    l2: float = 0.45        # link 2 length (m)
    m1: float = 1.2         # link 1 mass (kg), point mass at center of link
    m2: float = 0.9         # link 2 mass (kg), point mass at center of link
    gravity: float = 9.81   # m/s^2
    damping: float = 0.35   # viscous joint damping (N*m*s/rad)
    dt: float = 0.04        # control step (25 Hz)
    substeps: int = 4       # RK4 substeps per control step (100 Hz internal)


class PlanarArmOracle:
    """Deterministic RK4 physics simulator serving as independent ground truth."""

    STATE_DIM = 4
    ACTION_DIM = 2

    def __init__(
        self,
        config: PlanarArmConfig | None = None,
        envelope: SafetyEnvelope | None = None,
        obstacles: tuple[Obstacle, ...] = (),
    ) -> None:
        self.cfg = config or PlanarArmConfig()
        self.envelope = envelope or SafetyEnvelope()
        self.obstacles = obstacles

    def forward_kinematics(self, q: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Return elbow (x1, y1) and end-effector (x2, y2) positions in meters.

        Angles are measured counter-clockwise from the +x horizontal axis.
        """
        q1 = float(q[0])
        q2 = float(q[1])
        x1 = self.cfg.l1 * math.cos(q1)
        y1 = self.cfg.l1 * math.sin(q1)
        x2 = x1 + self.cfg.l2 * math.cos(q1 + q2)
        y2 = y1 + self.cfg.l2 * math.sin(q1 + q2)
        return np.array([x1, y1], dtype=np.float64), np.array([x2, y2], dtype=np.float64)

    def end_effector_xy(self, state: np.ndarray) -> np.ndarray:
        _, ee = self.forward_kinematics(state[:2])
        return ee

    def mechanical_energy(self, state: np.ndarray) -> float:
        """Compute total mechanical energy E = T + V (Joules)."""
        q1, q2, dq1, dq2 = (float(state[0]), float(state[1]), float(state[2]), float(state[3]))
        c = self.cfg
        lc1 = 0.5 * c.l1
        lc2 = 0.5 * c.l2
        i1 = (1.0 / 12.0) * c.m1 * c.l1**2
        i2 = (1.0 / 12.0) * c.m2 * c.l2**2

        m11 = c.m1 * lc1**2 + c.m2 * (c.l1**2 + lc2**2 + 2.0 * c.l1 * lc2 * math.cos(q2)) + i1 + i2
        m12 = c.m2 * (lc2**2 + c.l1 * lc2 * math.cos(q2)) + i2
        m22 = c.m2 * lc2**2 + i2

        kinetic = 0.5 * (m11 * dq1**2 + 2.0 * m12 * dq1 * dq2 + m22 * dq2**2)
        y_c1 = lc1 * math.sin(q1)
        y_c2 = c.l1 * math.sin(q1) + lc2 * math.sin(q1 + q2)
        potential = c.gravity * (c.m1 * y_c1 + c.m2 * y_c2)
        return kinetic + potential

    def acceleration(self, state: np.ndarray, torque: np.ndarray) -> np.ndarray:
        """Compute joint accelerations q_ddot from exact Lagrangian matrices."""
        q1, q2, dq1, dq2 = (float(state[0]), float(state[1]), float(state[2]), float(state[3]))
        tau1, tau2 = float(torque[0]), float(torque[1])
        c = self.cfg
        lc1 = 0.5 * c.l1
        lc2 = 0.5 * c.l2
        i1 = (1.0 / 12.0) * c.m1 * c.l1**2
        i2 = (1.0 / 12.0) * c.m2 * c.l2**2

        c2 = math.cos(q2)
        s2 = math.sin(q2)

        m11 = c.m1 * lc1**2 + c.m2 * (c.l1**2 + lc2**2 + 2.0 * c.l1 * lc2 * c2) + i1 + i2
        m12 = c.m2 * (lc2**2 + c.l1 * lc2 * c2) + i2
        m22 = c.m2 * lc2**2 + i2

        h = -c.m2 * c.l1 * lc2 * s2
        cor1 = h * (2.0 * dq1 * dq2 + dq2**2)
        cor2 = -h * (dq1**2)

        g1 = (c.m1 * lc1 + c.m2 * c.l1) * c.gravity * math.cos(q1) + c.m2 * lc2 * c.gravity * math.cos(q1 + q2)
        g2 = c.m2 * lc2 * c.gravity * math.cos(q1 + q2)

        rhs1 = tau1 - cor1 - g1 - c.damping * dq1
        rhs2 = tau2 - cor2 - g2 - c.damping * dq2

        det = m11 * m22 - m12 * m12
        ddq1 = (m22 * rhs1 - m12 * rhs2) / det
        ddq2 = (-m12 * rhs1 + m11 * rhs2) / det
        return np.array([ddq1, ddq2], dtype=np.float64)

    def _deriv(self, state: np.ndarray, torque: np.ndarray) -> np.ndarray:
        ddq = self.acceleration(state, torque)
        return np.array([state[2], state[3], ddq[0], ddq[1]], dtype=np.float64)

    def integrate_dynamics(self, state: np.ndarray, torque: np.ndarray) -> np.ndarray:
        """Advance state by one control step without safety-envelope projection.

        Energy conservation is a property of the continuous arm dynamics. Velocity
        clipping in ``step`` is a control-layer safety projection, not part of
        those dynamics, so conservative-system verification uses this integrator.
        """
        s = np.asarray(state, dtype=np.float64).copy()
        tau = np.asarray(torque, dtype=np.float64)
        h = self.cfg.dt / self.cfg.substeps
        for _ in range(self.cfg.substeps):
            k1 = self._deriv(s, tau)
            k2 = self._deriv(s + 0.5 * h * k1, tau)
            k3 = self._deriv(s + 0.5 * h * k2, tau)
            k4 = self._deriv(s + h * k3, tau)
            s = s + (h / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        return s

    def step(self, state: np.ndarray, action: np.ndarray) -> np.ndarray:
        """Advance state by one control step dt using RK4 substeps."""
        tau = np.clip(
            np.asarray(action, dtype=np.float64),
            -self.envelope.max_torque,
            self.envelope.max_torque,
        )
        s = self.integrate_dynamics(state, tau)
        s[0] = ((s[0] + math.pi) % (2.0 * math.pi)) - math.pi
        s[1] = ((s[1] + math.pi) % (2.0 * math.pi)) - math.pi
        s[2:] = np.clip(s[2:], -self.envelope.max_joint_vel_rad_s, self.envelope.max_joint_vel_rad_s)
        return s

    def rollout(self, initial_state: np.ndarray, actions: np.ndarray) -> np.ndarray:
        """Roll out an action sequence [H, 2] returning states [H+1, 4]."""
        states = np.zeros((len(actions) + 1, self.STATE_DIM), dtype=np.float64)
        states[0] = np.asarray(initial_state, dtype=np.float64)
        for t, a in enumerate(actions):
            states[t + 1] = self.step(states[t], a)
        return states

    @staticmethod
    def _point_to_segment_distance(p: np.ndarray, a: np.ndarray, b: np.ndarray) -> float:
        ab = b - a
        denom = float(np.dot(ab, ab))
        if denom < 1e-12:
            return float(np.linalg.norm(p - a))
        t = float(np.clip(np.dot(p - a, ab) / denom, 0.0, 1.0))
        proj = a + t * ab
        return float(np.linalg.norm(p - proj))

    def min_obstacle_clearance(self, state: np.ndarray) -> float:
        """Minimum Euclidean clearance (m) from either link to any obstacle."""
        if not self.obstacles:
            return float("inf")
        base = np.zeros(2, dtype=np.float64)
        elbow, ee = self.forward_kinematics(state[:2])
        min_clear = float("inf")
        for obs in self.obstacles:
            c = np.array([obs.x, obs.y], dtype=np.float64)
            d1 = self._point_to_segment_distance(c, base, elbow) - obs.radius
            d2 = self._point_to_segment_distance(c, elbow, ee) - obs.radius
            min_clear = min(min_clear, d1, d2)
        return min_clear

    def check_joint_limits(self, state: np.ndarray) -> bool:
        """Return True iff angles and velocities stay within the safety envelope."""
        return (
            abs(float(state[0])) <= self.envelope.max_joint_angle_rad
            and abs(float(state[1])) <= self.envelope.max_joint_angle_rad
            and abs(float(state[2])) <= self.envelope.max_joint_vel_rad_s
            and abs(float(state[3])) <= self.envelope.max_joint_vel_rad_s
        )
