"""حساب أبعاد هرم Pepper's Ghost من مقاس شاشة التابلت.

الفكرة: الشاشة نايمة على الأرض والشاشة لفوق، والهرم فوقها قمته لفوق.
كل وش من أوجه الهرم مايل 45° عن مستوى الشاشة، فالانعكاس بيطلع رأسي
والمجسم بيبان جوه الهرم.

المدخلات: عرض وارتفاع الشاشة (mm أو px).
المخرجات: ضلع القاعدة، ارتفاع الهرم، مقاس كل مثلث (الوتر = ضلع القاعدة)،
مقاس كل واحد من الأربع صور على الشاشة، ومقاس لوح الأكريليك المطلوب.

الحساب:
  - كل صورة مستطيل S × S/2، والأربع صور بتتحط في الاتجاهات الأربعة حوالين
    قاعدة الهرم. الشرطين الهندسيين: S ≤ عرض الشاشة، و S/2 ≤ (ارتفاع الشاشة/2 - S/2)
    يعني S ≤ ارتفاع الشاشة / 2. فـ S = min(عرض الشاشة, ارتفاع الشاشة / 2).
    (عشان كده التابلت المستطيل بيتحط بالطول: بيطلع هرم أكبر.)
  - الوش مايل 45°، فـ ارتفاع الهرم h = (S/2) × tan(45) = S/2.
  - طول ضلع المثلث المايل = sqrt(h² + (S/2)²) = S/√2.
  - زاوية القمة = 90° (مثلث قائم متساوي الساقين، الوتر هو ضلع القاعدة).
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass, asdict
from typing import Dict


@dataclass
class PyramidPlan:
    tablet_width: float
    tablet_height: float
    unit: str
    base_side: float          # ضلع قاعدة الهرم
    apex_height: float        # ارتفاع الهرم عن الشاشة
    face_slant: float         # طول الضلع المايل في المثلث
    face_tilt_deg: float      # ميل الوش عن مستوى الشاشة
    apex_angle_deg: float     # زاوية قمة المثلث
    view_width: float         # عرض الصورة الواحدة على الشاشة
    view_height: float        # ارتفاع الصورة الواحدة على الشاشة
    view_width_px: int
    view_height_px: int
    sheet_width: float        # لوح الأكريليك المطلوب (4 مثلثات)
    sheet_height: float
    base_margin: float        # حرف زيادة للتلزيق
    mirrors: int = 4

    def to_dict(self) -> Dict[str, float]:
        return asdict(self)

    def cut_plan_text(self) -> str:
        u = self.unit
        return (
            f"خطة القص ({self.mirrors} مرايا)\n"
            f"- مثلث قائم متساوي الساقين: الوتر (القاعدة) = {self.base_side:.1f} {u}، "
            f"كل ضلع = {self.face_slant:.1f} {u}، زاوية القمة = {self.apex_angle_deg:.0f}°\n"
            f"- زاوية الميل المطلوبة للوش = {self.face_tilt_deg:.0f}° عن مستوى الشاشة\n"
            f"- ارتفاع الهرم النهائي = {self.apex_height:.1f} {u}\n"
            f"- كل صورة على الشاشة = {self.view_width:.1f} × {self.view_height:.1f} {u} "
            f"({self.view_width_px} × {self.view_height_px} بكسل)\n"
            f"- لوح أكريليك 2-3 مم: {self.sheet_width:.1f} × {self.sheet_height:.1f} {u} "
            f"(4 مثلثات + حرف {self.base_margin:.0f} {u} للتلزيق)"
        )


def plan(tablet_width: float, tablet_height: float, unit: str = "mm",
         base_margin: float = 5.0, px_width: int = 1920, px_height: int = 1200) -> PyramidPlan:
    """يبني خطة الهرم من مقاس الشاشة. بيرفع ValueError على مدخلات غلط."""
    if tablet_width <= 0 or tablet_height <= 0:
        raise ValueError("مقاس الشاشة لازم يكون أكبر من صفر")

    base_side = min(tablet_width, tablet_height / 2.0)
    apex_height = base_side / 2.0
    face_slant = base_side / math.sqrt(2.0)
    view_width = base_side
    view_height = base_side / 2.0

    # نسبة الصورة على الشاشة الفعلية بالبكسل
    px_per_unit_x = px_width / tablet_width
    px_per_unit_y = px_height / tablet_height
    view_w_px = int(round(view_width * px_per_unit_x))
    view_h_px = int(round(view_height * px_per_unit_y))

    # أربع مثلثات (S × S/2 لكل واحد) بتترتب 2×2
    sheet_width = 2.0 * base_side + 2 * base_margin
    sheet_height = base_side + 2 * base_margin

    return PyramidPlan(
        tablet_width=tablet_width,
        tablet_height=tablet_height,
        unit=unit,
        base_side=round(base_side, 2),
        apex_height=round(apex_height, 2),
        face_slant=round(face_slant, 2),
        face_tilt_deg=45.0,
        apex_angle_deg=90.0,
        view_width=round(view_width, 2),
        view_height=round(view_height, 2),
        view_width_px=view_w_px,
        view_height_px=view_h_px,
        sheet_width=round(sheet_width, 2),
        sheet_height=round(sheet_height, 2),
        base_margin=base_margin,
    )


def orientation_hint(tablet_width: float, tablet_height: float) -> str:
    """أكبر هرم ممكن بيتحقق في أنهي اتجاه للتابلت."""
    landscape = plan(tablet_width, tablet_height)
    portrait = plan(tablet_height, tablet_width)
    if portrait.base_side > landscape.base_side * 1.05:
        return (f"حط التابلت بالطول: الهرم يبقى {portrait.base_side:.0f} mm "
                f"بدل {landscape.base_side:.0f} mm")
    return f"حط التابلت بالعرض: الهرم {landscape.base_side:.0f} mm"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="حساب أبعاد هرم Pepper's Ghost")
    parser.add_argument("--width", type=float, required=True, help="عرض الشاشة (mm)")
    parser.add_argument("--height", type=float, required=True, help="ارتفاع الشاشة (mm)")
    parser.add_argument("--unit", default="mm")
    parser.add_argument("--px-width", type=int, default=1920)
    parser.add_argument("--px-height", type=int, default=1200)
    args = parser.parse_args(argv)
    p = plan(args.width, args.height, unit=args.unit,
             px_width=args.px_width, px_height=args.px_height)
    print(p.cut_plan_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
