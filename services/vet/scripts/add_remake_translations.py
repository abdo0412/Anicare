"""Append the remake & complete EN/AR UI strings to the .po catalogs, then recompile .mo files."""
import subprocess
import sys
from pathlib import Path

VET = Path(__file__).resolve().parent.parent

NEW = {
    "Registre Sanitaire & Vaccination Vétérinaire": ("Sanitary Registry & Veterinary Vaccination", "السجل الصحي والتلقيح البيطري"),
    "Supervision Nationale": ("National supervision", "الإشراف الوطني"),
    "Exploitation": ("Holding", "المستثمرة"),
    "Praticien Vétérinaire": ("Veterinary practitioner", "طبيب بيطري ممارس"),
    "Session authentifiée": ("Authenticated session", "جلسة موثقة"),
    "Pipeline & Microservices": ("Pipeline & microservices", "خط المعالجة والخدمات المصغرة"),
    "Portail public": ("Public portal", "البوابة العامة"),
    "Supervision Nationale & Pipeline Microservices": ("National supervision & microservices pipeline", "الإشراف الوطني وخط الخدمات المصغرة"),
    "Registre Sanitaire de l'Exploitation": ("Holding sanitary registry", "السجل الصحي للمستثمرة"),
    "Registre Clinique & Campagnes de Vaccination": ("Clinic registry & vaccination campaigns", "سجل العيادة وحملات التلقيح"),
    "Registre National de Santé Animale & Traçabilité Vétérinaire": ("National livestock health registry & veterinary traceability", "السجل الوطني لصحة الحيوان والتتبع البيطري"),
    "Trois espaces": ("Three workspaces", "ثلاث مساحات"),
    "Pipeline Microservices": ("Microservices pipeline", "خط الخدمات المصغرة"),
    "Campagnes & Cliniques": ("Campaigns & clinics", "الحملات والعيادات"),
    "Traçabilité": ("Traceability", "التتبع"),
    "Accès Vétérinaire & Démo": ("Veterinarian & demo access", "دخول البيطري والتجربة"),
    # Top navigation & shared UI strings
    "Admin": ("Admin", "مدير النظام"),
    "Inscriptions": ("Registrations", "التسجيلات"),
    "Carnet": ("Booklet", "الدفتر"),
    "Cheptel": ("Herd", "القطيع"),
    "Rendez-vous": ("Appointments", "المواعيد"),
    "Profil": ("Profile", "الملف الشخصي"),
    "Lots": ("Batches", "الدفعات"),
    "Connectivité réseau": ("Network connectivity", "حالة الاتصال بالشبكة"),
    "Se déconnecter": ("Sign out", "تسجيل الخروج"),
    "Aucune campagne active.": ("No active campaigns.", "لا توجد حملات نشطة."),
    "Aucune clinique.": ("No clinics registered.", "لا توجد عيادات مسجلة."),
    "Nom d'utilisateur ou mot de passe incorrect.": ("Invalid username or password.", "اسم المستخدم أو كلمة المرور غير صحيحة."),
    "Note pour éleveur...": ("Note for farmer...", "ملاحظة للمربي..."),
    "Rendez-vous confirmé et notification envoyée à l'agriculteur (RabbitMQ).": (
        "Appointment confirmed and notification sent to the farmer (RabbitMQ).",
        "تم تأكيد الموعد وإرسال الإشعار إلى الفلاح (RabbitMQ).",
    ),
    "Génération asynchrone du rapport PDF lancée via RabbitMQ (file: reports.pdf_jobs · ID: %(eid)s).": (
        "Asynchronous PDF report generation queued via RabbitMQ (queue: reports.pdf_jobs · ID: %(eid)s).",
        "تم إطلاق التوليد غير المتزامن لتقرير PDF عبر RabbitMQ (الطابور: reports.pdf_jobs · المعرف: %(eid)s).",
    ),
    "Presented animals cannot exceed target count.": (
        "Presented animals cannot exceed target count.",
        "لا يمكن أن يتجاوز عدد الحيوانات المقدمة العدد المستهدف.",
    ),
    # Species, vaccines & statuses (both English keys and legacy French keys)
    "Cattle": ("Cattle", "أبقار"),
    "Bovin": ("Cattle", "أبقار"),
    "Sheep": ("Sheep", "أغنام"),
    "Ovin": ("Sheep", "أغنام"),
    "Goat": ("Goat", "ماعز"),
    "Caprin": ("Goat", "ماعز"),
    "Camel": ("Camel", "إبل"),
    "Camelin": ("Camel", "إبل"),
    "FMD": ("FMD", "الحمى القلاعية"),
    "Brucellosis": ("Brucellosis", "الحمى المالطية"),
    "Brucellose": ("Brucellosis", "الحمى المالطية"),
    "Sheep Pox": ("Sheep Pox", "جدري الأغنام"),
    "Clavelée ovine": ("Sheep Pox", "جدري الأغنام"),
    "PPR": ("PPR", "طاعون المجترات الصغيرة"),
    "recorded": ("Recorded", "مسجلة"),
    "succeeded": ("Succeeded", "ناجحة"),
}


def esc(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')


def append(lang, idx):
    po = VET / "locale" / lang / "LC_MESSAGES" / "django.po"
    text = po.read_text(encoding="utf-8")
    added = 0
    with po.open("a", encoding="utf-8") as fh:
        for msgid, tr in NEW.items():
            if f'msgid "{esc(msgid)}"' in text:
                continue
            fh.write(f'\nmsgid "{esc(msgid)}"\nmsgstr "{esc(tr[idx])}"\n')
            added += 1
    print(f"{lang}: added {added}")


append("en", 0)
append("ar", 1)
subprocess.run([sys.executable, str(VET / "scripts" / "compile_messages.py")], cwd=VET, check=True)
