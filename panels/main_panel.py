"""Main panel for the Camera Selector plugin."""

import math
import random
from pathlib import Path

import lichtfeld as lf
try:
    from lfs_plugins import ScrubFieldController, ScrubFieldSpec
except ImportError:
    from lfs_plugins.scrub_fields import ScrubFieldController, ScrubFieldSpec


DATA_MODEL = "camera_selector_panel"
SCRUB_FIELDS = {
    "percentage": ScrubFieldSpec(0.0, 100.0, 1.0, "%.0f", data_type=int),
    "distinct_overlap": ScrubFieldSpec(0.0, 100.0, 1.0, "%.0f", data_type=int),
    "cropbox_coverage": ScrubFieldSpec(0.0, 100.0, 1.0, "%.0f", data_type=int),
}


class CameraSelectorPanel(lf.ui.Panel):
    id = "camera_selector.main_panel"
    label = "Camera Selector"
    space = lf.ui.PanelSpace.MAIN_PANEL_TAB
    order = 120
    template = str(Path(__file__).resolve().with_name("main_panel.rml"))
    height_mode = lf.ui.PanelHeightMode.CONTENT

    def __init__(self):
        self._percentage = 25.0
        self._every_n = 2
        self._distinct_overlap = 65.0
        self._distinct_preview_count = None
        self._cropbox_preview_count = None
        self._cropbox_coverage = 40.0
        self._hide_disabled_cameras = False
        self._last_message = ""
        self._handle = None
        self._scrub_fields = ScrubFieldController(
            SCRUB_FIELDS,
            self._get_scrub_value,
            self._set_scrub_value,
        )

    @classmethod
    def poll(cls, context) -> bool:
        del context
        scene = lf.get_scene()
        return scene is not None and bool(cls._camera_nodes(scene))

    @staticmethod
    def _camera_nodes(scene):
        return [node for node in scene.get_nodes() if getattr(node, "has_camera", False)]

    @staticmethod
    def _target_count(total: int, percentage: float) -> int:
        if total <= 0:
            return 0
        clamped = max(0.0, min(100.0, float(percentage)))
        return min(total, int(math.floor((total * clamped / 100.0) + 0.5)))

    @staticmethod
    def _every_n_target_count(total: int, every_n: int) -> int:
        if total <= 0:
            return 0
        step = max(1, int(every_n))
        return (total + step - 1) // step

    def on_bind_model(self, ctx):
        model = ctx.create_data_model(DATA_MODEL)
        if model is None:
            return
        model.bind(
            "percentage",
            lambda: f"{self._percentage:.0f}",
            lambda value: self._set_scrub_value("percentage", value),
        )
        model.bind(
            "distinct_overlap",
            lambda: f"{self._distinct_overlap:.0f}",
            lambda value: self._set_scrub_value("distinct_overlap", value),
        )
        model.bind(
            "cropbox_coverage",
            lambda: f"{self._cropbox_coverage:.0f}",
            lambda value: self._set_scrub_value("cropbox_coverage", value),
        )
        model.bind("every_n", lambda: str(self._every_n), self._set_every_n_value)
        model.bind_func("camera_count", lambda: str(self._camera_count()))
        model.bind_func("enabled_count", lambda: str(self._enabled_count()))
        model.bind_func("random_target", lambda: str(self._random_target_count()))
        model.bind_func("every_n_target", lambda: str(self._every_n_target_count(self._camera_count(), self._every_n)))
        model.bind_func("distinct_target", self._distinct_target_text)
        model.bind_func("cropbox_target", self._cropbox_target_text)
        model.bind_event("apply_random", self._on_apply_random)
        model.bind_event("apply_every_n", self._on_apply_every_n)
        model.bind_event("calculate_distinct", self._on_calculate_distinct)
        model.bind_event("apply_distinct", self._on_apply_distinct)
        model.bind_event("calculate_cropbox", self._on_calculate_cropbox)
        model.bind_event("apply_cropbox", self._on_apply_cropbox)
        model.bind_event("step_every_n", self._step_every_n)
        self._handle = model.get_handle()
        self._dirty_fields(
            "percentage", "distinct_overlap", "cropbox_coverage", "camera_count", "enabled_count",
            "random_target", "every_n", "every_n_target", "distinct_target", "cropbox_target",
        )

    def on_mount(self, doc):
        self._scrub_fields.mount(doc)

    def on_update(self, doc):
        del doc
        self._dirty_fields("camera_count", "enabled_count", "random_target", "every_n", "every_n_target")
        return self._scrub_fields.sync_all()

    def on_unmount(self, doc):
        doc.remove_data_model(DATA_MODEL)
        self._handle = None
        self._scrub_fields.unmount()

    def draw(self, ui):
        scene = lf.get_scene()
        if scene is None:
            ui.text_disabled("No scene loaded.")
            return

        cameras = self._camera_nodes(scene)
        if not cameras:
            ui.text_disabled("No camera nodes found in the scene.")
            return

        ui.separator()
        changed, hide_disabled = ui.checkbox("Hide Disabled Cameras", self._hide_disabled_cameras)
        if changed:
            self._hide_disabled_cameras = bool(hide_disabled)
            self._sync_camera_visibility(cameras)

        if ui.button("Enable Selection"):
            self._set_selected(scene, cameras, True)
        if ui.button("Disable Selection"):
            self._set_selected(scene, cameras, False)

        if ui.button("Enable All"):
            self._set_all(scene, cameras, True)
        if ui.button("Disable All"):
            self._set_all(scene, cameras, False)
        if ui.button("Invert Selection"):
            self._invert_selection(scene, cameras)

        if self._last_message:
            ui.separator()
            ui.text_disabled(self._last_message)

    def _get_scrub_value(self, prop: str) -> float:
        if prop == "percentage":
            return float(self._percentage)
        if prop == "distinct_overlap":
            return float(self._distinct_overlap)
        if prop == "cropbox_coverage":
            return float(self._cropbox_coverage)
        return 0.0

    def _set_scrub_value(self, prop: str, value: float) -> None:
        if prop == "percentage":
            self._percentage = max(0.0, min(100.0, float(value)))
            self._dirty_fields("percentage", "random_target")
            return
        if prop == "distinct_overlap":
            self._distinct_overlap = max(0.0, min(100.0, float(value)))
            self._distinct_preview_count = None
            self._dirty_fields("distinct_overlap", "distinct_target")
            return
        if prop == "cropbox_coverage":
            self._cropbox_coverage = max(0.0, min(100.0, float(value)))
            self._cropbox_preview_count = None
            self._dirty_fields("cropbox_coverage", "cropbox_target")

    def _set_every_n_value(self, value) -> None:
        try:
            self._every_n = max(1, int(float(str(value).replace(",", "").strip())))
        except (TypeError, ValueError):
            self._every_n = 1
        self._dirty_fields("every_n", "every_n_target")

    def _on_apply_random(self, *_args) -> None:
        scene, cameras, _active = self._scene_snapshot()
        if scene is None or not cameras:
            return
        self._apply_random_selection(scene, cameras, self._target_count(len(cameras), self._percentage))

    def _on_apply_every_n(self, *_args) -> None:
        scene, cameras, _active = self._scene_snapshot()
        if scene is None or not cameras:
            return
        self._apply_every_n_selection(scene, cameras, self._every_n)

    def _on_calculate_distinct(self, *_args) -> None:
        _scene, cameras, _active = self._scene_snapshot()
        kept = self._select_distinct_cameras(cameras, self._distinct_overlap)
        self._distinct_preview_count = len(kept)
        self._last_message = f"Distinct would enable {len(kept)} of {len(cameras)} cameras."
        self._dirty_fields("distinct_target")
        lf.log.info(f"camera_selector: {self._last_message}")

    def _on_apply_distinct(self, *_args) -> None:
        scene, cameras, _active = self._scene_snapshot()
        if scene is None or not cameras:
            return
        selected = self._select_distinct_cameras(cameras, self._distinct_overlap)
        self._apply_camera_subset(scene, cameras, selected)
        self._distinct_preview_count = len(selected)
        self._last_message = f"Distinct enabled {len(selected)} of {len(cameras)} cameras."
        self._dirty_fields("enabled_count", "distinct_target")
        lf.log.info(f"camera_selector: {self._last_message}")

    def _on_calculate_cropbox(self, *_args) -> None:
        scene, cameras, _active = self._scene_snapshot()
        if scene is None or not cameras:
            return
        selected, message = self._select_cropbox_visible_cameras(scene, cameras)
        if selected is None:
            self._cropbox_preview_count = None
            self._last_message = message
        else:
            self._cropbox_preview_count = len(selected)
            self._last_message = f"Crop box would enable {len(selected)} of {len(cameras)} cameras."
        self._dirty_fields("cropbox_target")
        lf.log.info(f"camera_selector: {self._last_message}")

    def _on_apply_cropbox(self, *_args) -> None:
        scene, cameras, _active = self._scene_snapshot()
        if scene is None or not cameras:
            return
        selected, message = self._select_cropbox_visible_cameras(scene, cameras)
        if selected is None:
            self._cropbox_preview_count = None
            self._last_message = message
            self._dirty_fields("cropbox_target")
            lf.log.info(f"camera_selector: {self._last_message}")
            return
        self._apply_camera_subset(scene, cameras, selected)
        self._cropbox_preview_count = len(selected)
        self._last_message = f"Crop box enabled {len(selected)} of {len(cameras)} cameras."
        self._dirty_fields("enabled_count", "cropbox_target")
        lf.log.info(f"camera_selector: {self._last_message}")

    def _step_every_n(self, _handle, _event, args) -> None:
        delta = int(args[0]) if args else 0
        self._every_n = max(1, self._every_n + delta)
        self._dirty_fields("every_n", "every_n_target")

    def _scene_snapshot(self):
        scene = lf.get_scene()
        if scene is None:
            return None, [], 0
        cameras = self._camera_nodes(scene)
        active = int(getattr(scene, "active_camera_count", 0))
        return scene, cameras, active

    def _camera_count(self) -> int:
        _scene, cameras, _active = self._scene_snapshot()
        return len(cameras)

    def _enabled_count(self) -> int:
        _scene, _cameras, active = self._scene_snapshot()
        return active

    def _random_target_count(self) -> int:
        _scene, cameras, _active = self._scene_snapshot()
        return self._target_count(len(cameras), self._percentage)

    def _distinct_target_text(self) -> str:
        if self._distinct_preview_count is None:
            return "not calculated"
        return str(self._distinct_preview_count)

    def _cropbox_target_text(self) -> str:
        if self._cropbox_preview_count is None:
            return "not calculated"
        return str(self._cropbox_preview_count)

    def _dirty_fields(self, *names: str) -> None:
        if not self._handle:
            return
        for name in names:
            self._handle.dirty(name)

    def _apply_random_selection(self, scene, cameras, target: int):
        selected = random.sample(cameras, target) if target > 0 else []
        self._apply_camera_subset(scene, cameras, selected)
        self._last_message = f"Randomly enabled {len(selected)} of {len(cameras)} cameras."
        self._dirty_fields("enabled_count")
        lf.log.info(f"camera_selector: {self._last_message}")

    def _apply_every_n_selection(self, scene, cameras, every_n: int):
        step = max(1, int(every_n))
        selected = cameras[::step]
        self._apply_camera_subset(scene, cameras, selected)
        self._last_message = f"Enabled every {step} camera: {len(selected)} of {len(cameras)} cameras."
        self._dirty_fields("enabled_count")
        lf.log.info(f"camera_selector: {self._last_message}")

    def _set_all(self, scene, cameras, enabled: bool):
        for camera in cameras:
            scene.set_camera_training_enabled(camera.name, enabled)

        self._sync_camera_visibility(cameras, {camera.name for camera in cameras} if enabled else set())
        state = "Enabled" if enabled else "Disabled"
        self._last_message = f"{state} {len(cameras)} cameras."
        self._dirty_fields("enabled_count")
        lf.log.info(f"camera_selector: {self._last_message}")

    def _invert_selection(self, scene, cameras):
        enabled_names = set()
        for camera in cameras:
            enabled = not bool(getattr(camera, "training_enabled", True))
            scene.set_camera_training_enabled(camera.name, enabled)
            if enabled:
                enabled_names.add(camera.name)

        self._sync_camera_visibility(cameras, enabled_names)
        self._last_message = f"Inverted camera selection: {len(enabled_names)} of {len(cameras)} cameras enabled."
        self._dirty_fields("enabled_count")
        lf.log.info(f"camera_selector: {self._last_message}")

    def _set_selected(self, scene, cameras, enabled: bool):
        selected = self._selected_camera_nodes(scene)
        if not selected:
            self._last_message = "No selected camera nodes."
            lf.log.info(f"camera_selector: {self._last_message}")
            return

        for camera in selected:
            scene.set_camera_training_enabled(camera.name, enabled)

        self._sync_camera_visibility(cameras)
        state = "Enabled" if enabled else "Disabled"
        self._last_message = f"{state} {len(selected)} selected cameras."
        self._dirty_fields("enabled_count")
        lf.log.info(f"camera_selector: {self._last_message}")

    def _selected_camera_nodes(self, scene):
        result = []
        for name in lf.get_selected_node_names():
            node = scene.get_node(name)
            if node is not None and getattr(node, "has_camera", False):
                result.append(node)
        return result

    def _apply_camera_subset(self, scene, cameras, selected):
        selected_names = {camera.name for camera in selected}
        for camera in cameras:
            scene.set_camera_training_enabled(camera.name, camera.name in selected_names)
        self._sync_camera_visibility(cameras, selected_names)

    def _sync_camera_visibility(self, cameras, enabled_names=None):
        if enabled_names is None:
            enabled_names = {
                camera.name for camera in cameras
                if bool(getattr(camera, "training_enabled", True))
            }
        for camera in cameras:
            visible = True
            if self._hide_disabled_cameras:
                visible = camera.name in enabled_names
            try:
                lf.set_node_visibility(camera.name, visible)
            except Exception:
                try:
                    camera.visible = visible
                except Exception:
                    pass

    def _select_distinct_cameras(self, cameras, overlap_threshold: float):
        poses = [(camera, self._camera_pose(camera)) for camera in cameras]
        poses = [(camera, pose) for camera, pose in poses if pose is not None]
        if not poses:
            return []

        spacing = self._median_nearest_spacing([pose[0] for _camera, pose in poses])
        kept = []
        threshold = max(0.0, min(100.0, float(overlap_threshold)))
        for camera, pose in poses:
            if all(self._overlap_score(pose, kept_pose, spacing) < threshold for _kept_camera, kept_pose in kept):
                kept.append((camera, pose))
        return [camera for camera, _pose in kept]

    def _select_cropbox_visible_cameras(self, scene, cameras):
        cropbox_node = self._active_cropbox_node(scene)
        if cropbox_node is None:
            return None, "No crop box found. Select a crop box or a splat with a crop box."

        points = self._cropbox_sample_points(cropbox_node)
        if not points:
            return None, f"Could not read crop box geometry from {cropbox_node.name}."

        threshold = max(0.0, min(100.0, float(self._cropbox_coverage)))
        selected = []
        for camera in cameras:
            coverage = self._camera_cropbox_coverage(camera, points)
            if coverage > 0.0 and coverage >= threshold:
                selected.append(camera)
        return selected, ""

    def _active_cropbox_node(self, scene):
        for name in lf.get_selected_node_names():
            node = scene.get_node(name)
            if node is None:
                continue
            cropbox = node.cropbox()
            if cropbox is not None:
                return node
            cropbox_id = self._cropbox_id_for_splat(scene, node)
            if cropbox_id is not None:
                cropbox_node = scene.get_node_by_id(cropbox_id)
                if cropbox_node is not None and cropbox_node.cropbox() is not None:
                    return cropbox_node

        for node in scene.get_nodes():
            try:
                if node.cropbox() is not None:
                    return node
            except Exception:
                continue
        return None

    def _cropbox_id_for_splat(self, scene, node):
        try:
            cropbox_id = int(scene.get_cropbox_for_splat(node.id))
        except Exception:
            return None
        return cropbox_id if cropbox_id >= 0 else None

    def _cropbox_sample_points(self, cropbox_node):
        cropbox = cropbox_node.cropbox()
        if cropbox is None:
            return []
        try:
            bounds_min = self._vector3(cropbox.get("min"))
            bounds_max = self._vector3(cropbox.get("max"))
            transform = self._matrix4(cropbox_node.world_transform)
        except Exception:
            return []

        xs = (bounds_min[0], bounds_max[0])
        ys = (bounds_min[1], bounds_max[1])
        zs = (bounds_min[2], bounds_max[2])
        center = tuple((bounds_min[i] + bounds_max[i]) * 0.5 for i in range(3))
        local_points = [(x, y, z) for x in xs for y in ys for z in zs]
        local_points.append(center)
        return [self._mat4_point_mul(transform, point) for point in local_points]

    def _camera_cropbox_coverage(self, camera, points) -> float:
        try:
            r = self._matrix3(camera.camera_R)
            t = self._vector3(camera.camera_T)
            fx = float(camera.camera_focal_x or 0.0)
            fy = float(camera.camera_focal_y or 0.0)
            width = float(camera.camera_width or 0.0)
            height = float(camera.camera_height or 0.0)
        except Exception:
            return 0.0

        if fx <= 0.0 or fy <= 0.0 or width <= 0.0 or height <= 0.0:
            return 0.0

        projected = []
        for point in points:
            x_cam = r[0][0] * point[0] + r[0][1] * point[1] + r[0][2] * point[2] + t[0]
            y_cam = r[1][0] * point[0] + r[1][1] * point[1] + r[1][2] * point[2] + t[1]
            z_cam = r[2][0] * point[0] + r[2][1] * point[1] + r[2][2] * point[2] + t[2]
            if z_cam <= 1.0e-6:
                continue
            projected.append((fx * (x_cam / z_cam) + width * 0.5, fy * (y_cam / z_cam) + height * 0.5))

        if not projected:
            return 0.0

        min_u = min(point[0] for point in projected)
        max_u = max(point[0] for point in projected)
        min_v = min(point[1] for point in projected)
        max_v = max(point[1] for point in projected)
        clipped_min_u = max(0.0, min(width, min_u))
        clipped_max_u = max(0.0, min(width, max_u))
        clipped_min_v = max(0.0, min(height, min_v))
        clipped_max_v = max(0.0, min(height, max_v))
        covered_width = max(0.0, clipped_max_u - clipped_min_u)
        covered_height = max(0.0, clipped_max_v - clipped_min_v)
        return 100.0 * (covered_width * covered_height) / max(width * height, 1.0e-6)

    def _camera_pose(self, camera):
        try:
            r = self._matrix3(camera.camera_R)
            t = self._vector3(camera.camera_T)
            fx = float(camera.camera_focal_x or 0.0)
            fy = float(camera.camera_focal_y or 0.0)
            width = float(camera.camera_width or 0.0)
            height = float(camera.camera_height or 0.0)
        except Exception:
            return None

        if fx <= 0.0 or fy <= 0.0 or width <= 0.0 or height <= 0.0:
            half_fov = math.radians(30.0)
        else:
            half_fov = max(math.atan(width / (2.0 * fx)), math.atan(height / (2.0 * fy)))

        center = self._mat3_transpose_vec_mul(r, (-t[0], -t[1], -t[2]))
        forward = self._normalize(self._mat3_transpose_vec_mul(r, (0.0, 0.0, 1.0)))
        if forward is None:
            return None
        return center, forward, max(half_fov, math.radians(1.0))

    def _overlap_score(self, pose_a, pose_b, spacing: float) -> float:
        center_a, forward_a, half_fov_a = pose_a
        center_b, forward_b, half_fov_b = pose_b
        angle = math.acos(max(-1.0, min(1.0, self._dot(forward_a, forward_b))))
        angular_overlap = max(0.0, 1.0 - angle / max(half_fov_a + half_fov_b, 1.0e-6))
        distance = self._distance(center_a, center_b)
        distance_scale = max(spacing * 1.5, 1.0e-6)
        proximity = 1.0 / (1.0 + (distance / distance_scale) ** 2)
        return 100.0 * angular_overlap * proximity

    @staticmethod
    def _matrix3(tensor):
        data = tensor.cpu().tolist() if hasattr(tensor, "cpu") else tensor.tolist()
        if len(data) == 9 and not isinstance(data[0], (list, tuple)):
            return [list(map(float, data[i:i + 3])) for i in range(0, 9, 3)]
        return [list(map(float, row[:3])) for row in data[:3]]

    @staticmethod
    def _matrix4(value):
        data = value.cpu().tolist() if hasattr(value, "cpu") else value
        if hasattr(data, "tolist"):
            data = data.tolist()
        if len(data) == 16 and not isinstance(data[0], (list, tuple)):
            return [list(map(float, data[i:i + 4])) for i in range(0, 16, 4)]
        return [list(map(float, row[:4])) for row in data[:4]]

    @staticmethod
    def _vector3(value):
        data = value.cpu().tolist() if hasattr(value, "cpu") else value
        if hasattr(data, "tolist"):
            data = data.tolist()
        if data and isinstance(data[0], (list, tuple)):
            data = [row[0] for row in data]
        return tuple(float(x) for x in data[:3])

    @staticmethod
    def _mat3_transpose_vec_mul(m, v):
        return (
            m[0][0] * v[0] + m[1][0] * v[1] + m[2][0] * v[2],
            m[0][1] * v[0] + m[1][1] * v[1] + m[2][1] * v[2],
            m[0][2] * v[0] + m[1][2] * v[1] + m[2][2] * v[2],
        )

    @staticmethod
    def _mat4_point_mul(m, v):
        return (
            m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2] + m[0][3],
            m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2] + m[1][3],
            m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2] + m[2][3],
        )

    @staticmethod
    def _normalize(v):
        length = math.sqrt(sum(x * x for x in v))
        if length <= 1.0e-9:
            return None
        return tuple(x / length for x in v)

    @staticmethod
    def _dot(a, b) -> float:
        return sum(x * y for x, y in zip(a, b))

    @staticmethod
    def _distance(a, b) -> float:
        return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))

    def _median_nearest_spacing(self, centers):
        if len(centers) < 2:
            return 1.0
        nearest = []
        for idx, center in enumerate(centers):
            distances = [self._distance(center, other) for j, other in enumerate(centers) if j != idx]
            positive = [dist for dist in distances if dist > 1.0e-9]
            nearest.append(min(positive) if positive else 0.0)
        nearest.sort()
        midpoint = len(nearest) // 2
        spacing = nearest[midpoint] if len(nearest) % 2 else (nearest[midpoint - 1] + nearest[midpoint]) * 0.5
        return max(spacing, 1.0e-6)