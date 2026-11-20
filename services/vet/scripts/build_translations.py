import struct
from pathlib import Path

VET = Path(__file__).resolve().parent.parent

# Complete mapping: msgid -> (English translation, Arabic translation)
TRANSLATIONS = {
    "%(n)s lot(s) en stock faible.": (
        "%(n)s batch(es) low in stock.",
        "%(n)s دفعة (دفعات) بمخزون منخفض.",
    ),
    "%(n)s lot(s) expiré(s).": (
        "%(n)s expired batch(es).",
        "%(n)s دفعة (دفعات) منتهية الصلاحية.",
    ),
    "Actif": ("Active", "نشط"),
    "Actions": ("Actions", "الإجراءات"),
    "Activité récente": ("Recent activity", "النشاط الأخير"),
    "Administrateur": ("Administrator", "مدير النظام"),
    "Adresse": ("Address", "العنوان"),
    "Agriculteur": ("Farmer", "الفلاح"),
    "Agriculteur enregistré.": ("Farmer saved.", "تم حفظ الفلاح."),
    "Agriculteurs": ("Farmers", "الفلاحون"),
    "Ajustement (doses, + ou −)": ("Adjustment (doses, + or −)", "تعديل (جرعات، + أو −)"),
    "Animal": ("Animal", "الحيوان"),
    "Animal ajouté.": ("Animal added.", "تمت إضافة الحيوان."),
    "Animaux": ("Animals", "الحيوانات"),
    "Annuler": ("Cancel", "إلغاء"),
    "Annulée": ("Cancelled", "ملغاة"),
    "Approuver": ("Approve", "موافقة"),
    "Au": ("To", "إلى"),
    "Aucun agriculteur trouvé.": ("No farmers found.", "لا يوجد فلاحون."),
    "Aucun animal enregistré.": ("No animals registered.", "لا توجد حيوانات مسجلة."),
    "Aucun lot trouvé.": ("No vaccine batches found.", "لا توجد دفعات لقاح."),
    "Aucune campagne trouvée.": ("No campaigns found.", "لا توجد حملات."),
    "Aucune clinique enregistrée.": ("No clinics registered.", "لا توجد عيادات مسجلة."),
    "Aucune donnée pour ces filtres.": ("No data for these filters.", "لا توجد بيانات لهذه المعايير."),
    "Aucune inscription en attente.": ("No pending registrations.", "لا توجد طلبات تسجيل قيد الانتظار."),
    "Aucune opération récente enregistrée.": ("No recent operations recorded.", "لا توجد عمليات حديثة مسجلة."),
    "Aucune vaccination enregistrée pour cette campagne.": (
        "No vaccinations recorded for this campaign.",
        "لا توجد تلقيحات مسجلة لهذه الحملة.",
    ),
    "Base de données isolée du service": ("Isolated service database", "قاعدة بيانات الخدمة المعزولة"),
    "Campagne": ("Campaign", "الحملة"),
    "Campagne enregistrée.": ("Campaign saved.", "تم حفظ الحملة."),
    "Campagnes": ("Campaigns", "الحملات"),
    "Campagnes actives": ("Active campaigns", "الحملات النشطة"),
    "Ce champ est obligatoire.": ("This field is required.", "هذا الحقل مطلوب."),
    "Ce nom d'utilisateur est déjà utilisé.": ("This username is already taken.", "اسم المستخدم هذا مستخدم بالفعل."),
    "Ce numéro existe déjà pour cet agriculteur.": (
        "This tag number already exists for this farmer.",
        "هذا الرقم موجود مسبقًا لدى هذا الفلاح.",
    ),
    "Cet animal n'appartient pas à cet agriculteur.": (
        "This animal does not belong to this farmer.",
        "هذا الحيوان لا ينتمي إلى هذا الفلاح.",
    ),
    "Cette campagne cible une autre espèce.": (
        "This campaign targets a different species.",
        "هذه الحملة تستهدف نوعًا آخر.",
    ),
    "Cette demande est déjà en cours de traitement.": (
        "This request is already being processed.",
        "هذا الطلب قيد المعالجة بالفعل.",
    ),
    "Cette vaccination était déjà enregistrée.": (
        "This vaccination was already recorded.",
        "هذا التلقيح مسجّل مسبقًا.",
    ),
    "Choisir la langue": ("Choose language", "اختيار اللغة"),
    "Clinique": ("Clinic", "العيادة"),
    "Clinique enregistrée.": ("Clinic saved.", "تم حفظ العيادة."),
    "Cliniques": ("Clinics", "العيادات"),
    "Cliniques vétérinaires": ("Veterinary clinics", "العيادات البيطرية"),
    "Compte réactivé.": ("Account reactivated.", "تمت إعادة تفعيل الحساب."),
    "Compte suspendu.": ("Account suspended.", "تم تعليق الحساب."),
    "Connexion": ("Sign in", "تسجيل الدخول"),
    "Coordonnées": ("Contact details", "بيانات الاتصال"),
    "Correction de stock": ("Stock correction", "تصحيح المخزون"),
    "Date": ("Date", "التاريخ"),
    "Date de naissance": ("Birth date", "تاريخ الميلاد"),
    "Date de vaccination": ("Vaccination date", "تاريخ التلقيح"),
    "Demande d'inscription": ("Registration request", "طلب تسجيل حساب"),
    "Demander une inscription (Vétérinaire / Agriculteur)": (
        "Submit a registration request (Veterinarian / Farmer)",
        "تقديم طلب تسجيل (طبيب بيطري / فلاح)",
    ),
    "Doses": ("Doses", "الجرعات"),
    "Doses administrées": ("Doses administered", "الجرعات المعطاة"),
    "Doses par flacon": ("Doses per vial", "جرعات لكل قارورة"),
    "Du": ("From", "من"),
    "Début": ("Start date", "البداية"),
    "Déconnexion": ("Log out", "تسجيل الخروج"),
    "Détails": ("Details", "التفاصيل"),
    "E-mail": ("Email", "البريد الإلكتروني"),
    "En attente": ("Pending", "قيد الانتظار"),
    "En cours": ("Active", "جارية"),
    "En ligne": ("Online", "متصل"),
    "Enregistrer": ("Save", "حفظ"),
    "Enregistrer la vaccination": ("Record vaccination", "تسجيل التلقيح"),
    "Enregistrer une vaccination": ("Record a vaccination", "تسجيل تلقيح"),
    "Envoyer": ("Submit", "إرسال"),
    "Envoyer la demande": ("Submit registration request", "إرسال طلب التسجيل"),
    "Erreur": ("Error", "خطأ"),
    "Espace Administrateur": ("Administrator Workspace", "فضاء الإدارة"),
    "Espace Vétérinaire": ("Veterinarian Workspace", "فضاء الطبيب البيطري"),
    "Espèce": ("Species", "النوع"),
    "Espèce ciblée": ("Target species", "النوع المستهدف"),
    "Expiration": ("Expiration", "تاريخ الصلاحية"),
    "Expiré": ("Expired", "منتهي الصلاحية"),
    "Filtrer": ("Filter", "تصفية"),
    "Fin": ("End date", "النهاية"),
    "Flacons retournés": ("Returned vials", "القارورات المُرجعة"),
    "Générer": ("Generate", "إنشاء"),
    "ID agriculteur": ("Farmer ID", "معرّف الفلاح"),
    "ID animal": ("Animal ID", "معرّف الحيوان"),
    "ID campagne": ("Campaign ID", "معرّف الحملة"),
    "Impossible de suspendre un compte super-administrateur.": (
        "Cannot suspend a super-administrator account.",
        "لا يمكن تعليق حساب المدير العام.",
    ),
    "Inactif": ("Inactive", "غير نشط"),
    "Informations incomplètes ou non vérifiées.": (
        "Incomplete or unverified information.",
        "معلومات غير مكتملة أو غير موثقة.",
    ),
    "Inscription approuvée et compte activé.": (
        "Registration approved and account activated.",
        "تمت الموافقة على التسجيل وتفعيل الحساب.",
    ),
    "Inscription rejetée.": ("Registration rejected.", "تم رفض طلب التسجيل."),
    "Inscriptions en attente": ("Pending registrations", "طلبات التسجيل المعلقة"),
    "Inscrit le": ("Registered on", "تاريخ التسجيل"),
    "Journal des opérations idempotentes": ("Idempotent operations log", "سجل العمليات الموثقة"),
    "L'ajustement ne peut pas être nul.": ("Adjustment cannot be zero.", "لا يمكن أن يكون التعديل صفرًا."),
    "La date de fin doit suivre la date de début.": (
        "End date must be after start date.",
        "يجب أن يكون تاريخ النهاية بعد تاريخ البداية.",
    ),
    "La date est en dehors des dates de la campagne.": (
        "Date is outside the campaign period.",
        "التاريخ خارج فترة الحملة.",
    ),
    "La date ne peut pas être dans le futur.": (
        "Date cannot be in the future.",
        "لا يمكن أن يكون التاريخ في المستقبل.",
    ),
    "La prochaine vaccination doit suivre la date de vaccination.": (
        "Next due date must be after the vaccination date.",
        "يجب أن يكون التلقيح القادم بعد تاريخ التلقيح.",
    ),
    "Le mot de passe doit contenir au moins 6 caractères.": (
        "Password must be at least 6 characters.",
        "يجب أن تتكون كلمة المرور من 6 أحرف على الأقل.",
    ),
    "Le nom de la clinique est obligatoire.": ("Clinic name is required.", "اسم العيادة مطلوب."),
    "Le service de stock a refusé l'opération.": (
        "The stock service rejected the operation.",
        "رفضت خدمة المخزون العملية.",
    ),
    "Le service de stock est indisponible.": (
        "The stock service is unavailable.",
        "خدمة المخزون غير متاحة.",
    ),
    "Le service de stock est indisponible. Les lots ne peuvent pas être chargés.": (
        "The stock service is unavailable. Vaccine batches cannot be loaded.",
        "خدمة المخزون غير متاحة. تعذّر تحميل دفعات اللقاح.",
    ),
    "Le service de stock est indisponible. Les soldes ne peuvent pas être affichés.": (
        "The stock service is unavailable. Balances cannot be displayed.",
        "خدمة المخزون غير متاحة. تعذّر عرض الأرصدة.",
    ),
    "Le service de stock est indisponible. Réessayez plus tard.": (
        "The stock service is unavailable. Please try again later.",
        "خدمة المخزون غير متاحة. أعد المحاولة لاحقًا.",
    ),
    "Le service de stock ne répond pas : l'opération est peut-être enregistrée. Vérifiez avant de renvoyer.": (
        "The stock service is not responding: the operation may have been recorded. Check before resending.",
        "خدمة المخزون لا تستجيب: قد تكون العملية سُجّلت. تحقق قبل إعادة الإرسال.",
    ),
    "Le service de vaccination est indisponible : le rapport ne peut pas être généré.": (
        "The vaccination service is unavailable: the report cannot be generated.",
        "خدمة التلقيح غير متاحة: تعذّر إنشاء التقرير.",
    ),
    "Le service de vaccination est indisponible : statistiques non affichées.": (
        "The vaccination service is unavailable: statistics cannot be displayed.",
        "خدمة التلقيح غير متاحة: الإحصائيات غير معروضة.",
    ),
    "Le solde du lot est géré uniquement par le registre de stock ; il est mis à jour par le service de vaccination.": (
        "Batch balance is managed exclusively by the stock ledger and updated by the vaccination service.",
        "رصيد الدفعة يُدار فقط بواسطة سجل المخزون ويتم تحديثه عبر خدمة التلقيح.",
    ),
    "Les nouveaux comptes restent en attente jusqu'à validation par l'administrateur.": (
        "New accounts remain in pending status until approved by the administrator.",
        "تبقى الحسابات الجديدة قيد الانتظار حتى تتم المصادقة عليها من طرف المدير.",
    ),
    "Les soldes et les ajustements sont gérés uniquement par le registre de stock.": (
        "Balances and adjustments are managed exclusively by the stock ledger.",
        "الأرصدة والتعديلات تُدار فقط بواسطة سجل المخزون.",
    ),
    "Lieu": ("Location", "المكان"),
    "Lot": ("Batch", "الدفعة"),
    "Lot de vaccin": ("Vaccine batch", "دفعة اللقاح"),
    "Lot de vaccins": ("Vaccine batch", "دفعة اللقاحات"),
    "Lots de vaccins": ("Vaccine batches", "دفعات اللقاحات"),
    "Microservices & Infrastructure": ("Microservices & Infrastructure", "الخدمات المصغرة والبنية التحتية"),
    "Mode autonome": ("Standalone mode", "الوضع المستقل"),
    "Modifier": ("Edit", "تعديل"),
    "Modifier l'agriculteur": ("Edit farmer", "تعديل الفلاح"),
    "Modifier la campagne": ("Edit campaign", "تعديل الحملة"),
    "Mot de passe": ("Password", "كلمة المرور"),
    "Motif": ("Reason", "السبب"),
    "Motif du rejet": ("Rejection reason", "سبب الرفض"),
    "Navigation": ("Navigation", "التصفح"),
    "Nom": ("Name", "الاسم"),
    "Nom A→Z": ("Name A→Z", "الاسم أ←ي"),
    "Nom Z→A": ("Name Z→A", "الاسم ي←أ"),
    "Nom complet": ("Full name", "الاسم الكامل"),
    "Nom d'utilisateur": ("Username", "اسم المستخدم"),
    "Nom, téléphone, e-mail": ("Name, phone, email", "الاسم، الهاتف، البريد"),
    "Normal": ("Normal", "عادي"),
    "Notes": ("Notes", "ملاحظات"),
    "Nouvel agriculteur": ("New farmer", "فلاح جديد"),
    "Nouvel animal": ("New animal", "حيوان جديد"),
    "Nouvelle campagne": ("New campaign", "حملة جديدة"),
    "Nouvelle clinique": ("New clinic", "عيادة جديدة"),
    "Numéro de téléphone invalide.": ("Invalid phone number.", "رقم هاتف غير صالح."),
    "N° animal": ("Animal tag", "رقم الحيوان"),
    "N° d'agrément vétérinaire": ("Veterinary license no.", "رقم الاعتماد البيطري"),
    "N° d'identification": ("Tag number", "رقم التعريف"),
    "N° de lot": ("Batch number", "رقم الدفعة"),
    "Opération": ("Operation", "العملية"),
    "Opération enregistrée dans le registre de stock.": (
        "Operation recorded in the stock ledger.",
        "تم تسجيل العملية في سجل المخزون.",
    ),
    "Opérations vétérinaires": ("Veterinary Operations", "العمليات البيطرية"),
    "Plus d'animaux": ("Most animals", "الأكثر حيوانات"),
    "Plus récents": ("Most recent", "الأحدث"),
    "Point d'accès": ("Endpoint", "نقطة الاتصال"),
    "Prochaine vaccination": ("Next due date", "التلقيح القادم"),
    "Progression": ("Progress", "التقدم"),
    "Race": ("Breed", "السلالة"),
    "Rapport": ("Report", "تقرير"),
    "Rapports": ("Reports", "التقارير"),
    "Rapports de vaccination": ("Vaccination reports", "تقارير التلقيح"),
    "Rechercher": ("Search", "بحث"),
    "Refusé par le service de stock : %(m)s": (
        "Rejected by stock service: %(m)s",
        "رفضته خدمة المخزون: %(m)s",
    ),
    "Registre de services & contrôles de santé": (
        "Service registry & health checks",
        "سجل الخدمات وفحوصات الجاهزية",
    ),
    "Rejeter": ("Reject", "رفض"),
    "Rejeté": ("Rejected", "مرفوض"),
    "Retour de flacons": ("Vial returns", "إرجاع القارورات"),
    "Réactiver": ("Reactivate", "إعادة التفعيل"),
    "Réf.": ("Ref.", "المرجع"),
    "Répertoire des cliniques": ("Clinics directory", "دليل العيادات"),
    "Rôle": ("Role", "الدور"),
    "Rôle invalide.": ("Invalid role.", "دور غير صالح."),
    "Se connecter": ("Sign in", "تسجيل الدخول"),
    "Service": ("Service", "الخدمة"),
    "Service Comptes & Authentification": (
        "Accounts & Authentication Service",
        "خدمة الحسابات والمصادقة",
    ),
    "Service Vétérinaire, Registre & Stock": (
        "Veterinary, Registry & Stock Service",
        "خدمة الطب البيطري والسجل والمخزون",
    ),
    "Solde (doses)": ("Balance (doses)", "الرصيد (جرعات)"),
    "Solde du lot après l'opération : %(n)s doses.": (
        "Batch balance after operation: %(n)s doses.",
        "رصيد الدفعة بعد العملية: %(n)s جرعة.",
    ),
    "Soldes fournis par le registre de stock (source de référence).": (
        "Balances provided by the stock ledger (authoritative source).",
        "الأرصدة مقدَّمة من سجل المخزون (المصدر المرجعي).",
    ),
    "Statut": ("Status", "الحالة"),
    "Statut de vaccination": ("Vaccination status", "حالة التلقيح"),
    "Stock faible": ("Low stock", "مخزون منخفض"),
    "Stock insuffisant dans ce lot (solde actuel : %(n)s doses).": (
        "Insufficient stock in this batch (current balance: %(n)s doses).",
        "مخزون غير كافٍ في هذه الدفعة (الرصيد الحالي: %(n)s جرعة).",
    ),
    "Suspendre": ("Suspend", "تعليق"),
    "Suspendu": ("Suspended", "معلّق"),
    "Tableau de bord": ("Dashboard", "لوحة التحكم"),
    "Tableau de bord Administrateur": ("Administrator Dashboard", "لوحة تحكم المدير"),
    "Terminée": ("Completed", "منتهية"),
    "Tous": ("All", "الكل"),
    "Toutes": ("All", "الكل"),
    "Trier par": ("Sort by", "ترتيب حسب"),
    "Télécharger (CSV)": ("Download (CSV)", "تنزيل (CSV)"),
    "Téléphone": ("Phone", "الهاتف"),
    "Utilisateur": ("User", "المستخدم"),
    "Utilisateurs": ("Users", "المستخدمون"),
    "Utilisateurs & Comptes": ("Users & Accounts", "المستخدمون والحسابات"),
    "Vaccin": ("Vaccine", "اللقاح"),
    "Vaccin ou n° de lot": ("Vaccine or batch number", "اللقاح أو رقم الدفعة"),
    "Vaccination": ("Vaccination", "التلقيح"),
    "Vaccination enregistrée.": ("Vaccination recorded.", "تم تسجيل التلقيح."),
    "Vaccinations": ("Vaccinations", "التلقيحات"),
    "Vacciner": ("Vaccinate", "تلقيح"),
    "Validation des inscriptions": ("Validate registrations", "المصادقة على التسجيلات"),
    "Voir tout": ("View all", "عرض الكل"),
    "Votre demande d'inscription a été envoyée. Votre compte reste en attente jusqu'à validation par l'administrateur.": (
        "Your registration request has been submitted. Your account remains pending until approved by the administrator.",
        "تم إرسال طلب التسجيل الخاص بك. سيبقى حسابك قيد الانتظار حتى تتم المصادقة عليه من طرف المدير.",
    ),
    "Vétérinaire": ("Veterinarian", "طبيب بيطري"),
    "Vétérinaires": ("Veterinarians", "الأطباء البيطريون"),
    "Vétérinaires actifs": ("Active veterinarians", "الأطباء البيطريون النشطون"),
    "Wilaya": ("Wilaya", "الولاية"),
    "À venir": ("Planned", "قادمة"),
    "État de la plateforme": ("Platform status", "حالة المنصة"),
    "État du lot": ("Batch status", "حالة الدفعة"),
    "État du stock": ("Stock status", "حالة المخزون"),
    "— Aucune campagne —": ("— No campaign —", "— بدون حملة —"),
    "— Choisir un agriculteur —": ("— Select a farmer —", "— اختر فلاحًا —"),
    "— Choisir un animal —": ("— Select an animal —", "— اختر حيوانًا —"),
    "— Choisir un lot —": ("— Select a vaccine batch —", "— اختر دفعة لقاح —"),
    "Espace Agriculteur": ("Farmer Workspace", "فضاء الفلاح"),
    "Mon carnet de vaccination": ("My Vaccination Booklet", "دفتر التلقيح الخاص بي"),
    "Mon profil": ("My Profile", "ملفي الشخصي"),
    "Imprimer le carnet": ("Print Booklet", "طباعة الدفتر"),
    "Animaux vaccinés": ("Vaccinated animals", "الحيوانات الملقحة"),
    "Doses administrées": ("Doses administered", "الجرعات المقدمة"),
    "Recensement du cheptel par espèce": ("Livestock Census by Species", "إحصاء القطيع حسب النوع"),
    "Effectif recensé": ("Registered count", "العدد المسجل"),
    "Animaux de l'exploitation": ("Holding Animals", "حيوانات المستثمرة"),
    "Historique des vaccinations": ("Vaccination History", "سجل التلقيحات"),
    "Prochain rappel": ("Next booster due", "موعد التذكير القادم"),
    "Aucune vaccination enregistrée pour cette exploitation.": (
        "No vaccinations recorded for this holding yet.",
        "لا توجد تلقيحات مسجلة لهذه المستثمرة بعد.",
    ),
    "Informations de l'exploitation": ("Holding Information", "معلومات المستثمرة الفلاحية"),
    "Clinique vétérinaire de rattachement": ("Assigned Veterinary Clinic", "العيادة البيطرية المعتمدة"),
    "Télécharger (PDF)": ("Download (PDF)", "تنزيل (PDF)"),
    "%(n)s lot(s) expire(nt) dans moins de 30 jours.": (
        "%(n)s batch(es) expiring within 30 days.",
        "%(n)s دفعة (دفعات) تنتهي صلاحيتها خلال أقل من 30 يومًا.",
    ),
    "Flacons restants (est.)": ("Estimated vials remaining", "القارورات المتبقية (تقديريًا)"),
    "Historique des ajustements": ("Stock Adjustments Log", "سجل تعديلات المخزون"),
    "En ligne": ("Online", "متصل"),
    "Hors ligne (file locale)": ("Offline (Local Queue)", "غير متصل (طابور محلي)"),
    "vaccination(s) en attente de synchronisation.": (
        "vaccination(s) queued for synchronization.",
        "عملية (عمليات) تلقيح في انتظار المزامنة.",
    ),
    "Synchroniser maintenant": ("Sync Now", "مزامنة الآن"),
    "Répartition par Wilaya": ("Breakdown by Wilaya", "التوزيع حسب الولاية"),
    "Accès restreint": ("Restricted Access", "وصول مقيّد"),
    "Cette page appartient à un autre espace de travail.": (
        "This page belongs to a different workspace.",
        "هذه الصفحة تنتمي إلى فضاء عمل آخر.",
    ),
    "Votre compte actuel n'a pas les droits requis pour accéder à cette section.": (
        "Your current account does not have permission to access this section.",
        "حسابك الحالي لا يملك الصلاحيات اللازمة للوصول إلى هذا القسم.",
    ),
    "Aller à mon espace": ("Go to My Workspace", "الذهاب إلى فضائي"),
    "Changer de compte": ("Switch Account", "تغيير الحساب"),
    "Page d'accueil": ("Home Page", "الصفحة الرئيسية"),
    "Rendez-vous & Demandes": ("Appointments & Requests", "المواعيد والطلبات"),
    "Rendez-vous & Demandes des Éleveurs": ("Farmer Appointments & Requests", "مواعيد وطلبات المربين"),
    "Demander un vétérinaire": ("Book a Veterinarian", "طلب طبيب بيطري"),
    "Demander un vétérinaire & Rendez-vous": ("Book a Veterinarian & Appointments", "طلب طبيب بيطري والمواعيد"),
    "Mon cheptel (Animaux)": ("My Herd (Animals)", "قطيعي (الحيوانات)"),
    "Demande de vaccination": ("Vaccination Request", "طلب تلقيح"),
    "Urgence / Animal malade": ("Emergency / Sick Animal", "حالة طارئة / حيوان مريض"),
    "Contrôle sanitaire du cheptel": ("Herd Health Checkup", "فحص صحي للقطيع"),
    "Rendez-vous fixé": ("Scheduled", "موعد مؤكد"),
    "Type de demande": ("Request Type", "نوع الطلب"),
    "Type de demande invalide.": ("Invalid request type.", "نوع طلب غير صالح."),
    "Date souhaitée": ("Preferred Date", "التاريخ المرغوب"),
    "Date confirmée": ("Confirmed Date", "التاريخ المؤكد"),
    "Motif / Symptômes": ("Reason / Symptoms", "السبب / الأعراض"),
    "Réponse du vétérinaire": ("Veterinarian Response", "رد الطبيب البيطري"),
    "Nouvelle mise à jour de votre vétérinaire :": (
        "New update from your veterinarian:",
        "تحديث جديد من طبيبك البيطري:",
    ),
    "Voir mes rendez-vous": ("View My Appointments", "عرض مواعيدي"),
    "Ajouter un animal": ("Add Animal", "إضافة حيوان"),
    "Rendez-vous actifs": ("Active Appointments", "المواعيد النشطة"),
    "Prochains rendez-vous vétérinaires": ("Upcoming Veterinary Appointments", "المواعيد البيطرية القادمة"),
    "Aucun rendez-vous en cours.": ("No active appointments.", "لا توجد مواعيد جارية."),
    "Gérer mon cheptel": ("Manage My Herd", "إدارة قطيعي"),
    "Ajouter un animal à mon exploitation": ("Add an Animal to My Holding", "إضافة حيوان إلى مستثمرتي"),
    "Enregistrez directement vos animaux pour faciliter le suivi sanitaire et les demandes de vaccination.": (
        "Register your animals directly to streamline health tracking and vaccination requests.",
        "سجّل حيواناتك مباشرة لتسهيل المتابعة الصحية وطلبات التلقيح.",
    ),
    "Enregistrer l'animal": ("Save Animal", "حفظ الحيوان"),
    "Vous avez reçu une réponse de votre clinique vétérinaire :": (
        "You have received a response from your veterinary clinic:",
        "لقد تلقيت ردًا من عيادتك البيطرية:",
    ),
    "Marquer comme lu": ("Mark as Read", "تحديد كمقروء"),
    "Notifications marquées comme lues.": ("Notifications marked as read.", "تم تحديد الإشعارات كمقروءة."),
    "Demande de rendez-vous annulée.": ("Appointment request cancelled.", "تم إلغاء طلب الموعد."),
    "Votre demande de visite vétérinaire a été envoyée à la clinique.": (
        "Your veterinary visit request has been sent to the clinic.",
        "تم إرسال طلب الزيارة البيطرية إلى العيادة.",
    ),
    "Nouvelle demande de visite vétérinaire": ("New Veterinary Visit Request", "طلب زيارة بيطرية جديد"),
    "Réservez une intervention auprès de votre clinique vétérinaire pour une vaccination, un contrôle sanitaire ou une urgence.": (
        "Book a visit with your veterinary clinic for a vaccination, health checkup, or emergency.",
        "احجز تدخلاً لدى عيادتك البيطرية من أجل تلقيح أو فحص صحي أو حالة طارئة.",
    ),
    "Clinique vétérinaire": ("Veterinary Clinic", "العيادة البيطرية"),
    "Animal concerné (ou tout le cheptel)": ("Target Animal (or Entire Herd)", "الحيوان المعني (أو كل القطيع)"),
    "— Tout le cheptel —": ("— Entire Herd —", "— كل القطيع —"),
    "Tout le cheptel": ("Entire Herd", "كل القطيع"),
    "Campagne (optionnel)": ("Campaign (optional)", "الحملة (اختياري)"),
    "Décrivez votre besoin (ex: vaccination FMD, symptômes observés, nombre de têtes)...": (
        "Describe your request (e.g., FMD vaccination, observed symptoms, headcount)...",
        "اشرح طلبك (مثال: تلقيح الحمى القلاعية، الأعراض الملاحظة، عدد الرؤوس)...",
    ),
    "Envoyer la demande au vétérinaire": ("Send Request to Veterinarian", "إرسال الطلب إلى الطبيب البيطري"),
    "Mes demandes & suivi des rendez-vous": ("My Requests & Appointment Tracking", "طلباتي ومتابعة المواعيد"),
    "Demande": ("Request", "الطلب"),
    "Dates": ("Dates", "التواريخ"),
    "Statut & Réponse": ("Status & Response", "الحالة والرد"),
    "Souhaitée": ("Preferred", "مرغوب"),
    "Confirmée": ("Confirmed", "مؤكد"),
    "Profil de l'exploitation mis à jour.": ("Holding profile updated.", "تم تحديث ملف المستثمرة الفلاحية."),
    "Vaccination effectuée et carnet mis à jour.": (
        "Vaccination completed and booklet updated.",
        "تم إجراء التلقيح وتحديث الدفتر الصحي.",
    ),
    "Rendez-vous confirmé par le vétérinaire.": (
        "Appointment confirmed by the veterinarian.",
        "تم تأكيد الموعد من طرف الطبيب البيطري.",
    ),
    "Rendez-vous confirmé et notification envoyée à l'agriculteur.": (
        "Appointment confirmed and notification sent to the farmer.",
        "تم تأكيد الموعد وإرسال إشعار إلى الفلاح.",
    ),
    "Visite marquée comme terminée.": ("Visit marked as completed.", "تم تحديد الزيارة كمنتهية."),
    "Rendez-vous annulé.": ("Appointment cancelled.", "تم إلغاء الموعد."),
    "Actions & Confirmation": ("Actions & Confirmation", "الإجراءات والتأكيد"),
    "Note pour l'agriculteur...": ("Note for the farmer...", "ملاحظة للفلاح..."),
    "Confirmer RDV": ("Confirm Visit", "تأكيد الموعد"),
    "Aucune demande de rendez-vous trouvée.": ("No appointment requests found.", "لا توجد طلبات مواعيد."),
    "Accédez à votre espace Éleveur, Vétérinaire ou Administrateur.": (
        "Sign in to your Farmer, Veterinarian, or Administrator workspace.",
        "ادخل إلى فضاء المربي أو الطبيب البيطري أو المدير.",
    ),
    "Plateforme Nationale de Santé Animale & Vaccination": (
        "National Livestock Health & Vaccination Platform",
        "المنصة الوطنية للصحة الحيوانية والتلقيح",
    ),
    "Créer un compte": ("Create Account", "إنشاء حساب"),
    "Santé Animale & Traçabilité Vétérinaire": (
        "Livestock Health & Veterinary Traceability",
        "الصحة الحيوانية والتتبع البيطري",
    ),
    "Protégez votre cheptel et réservez votre vétérinaire en quelques clics": (
        "Protect Your Livestock & Book Your Veterinarian in Clicks",
        "احمِ قطيعك واحجز طبيبك البيطري في بضع نقرات",
    ),
    "AniCare connecte directement les éleveurs algériens aux cliniques vétérinaires agréées : gérez vos animaux, demandez une visite ou une vaccination à la ferme, et suivez votre carnet sanitaire numérique.": (
        "AniCare directly connects Algerian livestock farmers with licensed veterinary clinics: manage your herd, request an on-farm visit or vaccination, and track your digital health booklet.",
        "تربط منصة أنيكار المربين الجزائريين مباشرة بالعيادات البيطرية المعتمدة: أدر حيواناتك، اطلب زيارة أو تلقيحًا في المزرعة، وتابع دفترك الصحي الرقمي.",
    ),
    "Je suis Éleveur — S'inscrire": ("I am a Farmer — Register", "أنا مربي — التسجيل"),
    "Connexion Vétérinaire / Éleveur": ("Veterinarian / Farmer Sign In", "دخول الطبيب البيطري / المربي"),
    "Indicateurs de la plateforme en direct": ("Live Platform Indicators", "مؤشرات المنصة المباشرة"),
    "Exploitations inscrites": ("Registered Holdings", "المستثمرات المسجلة"),
    "Animaux identifiés": ("Tagged Animals", "الحيوانات المعرّفة"),
    "Cliniques partenaires": ("Partner Clinics", "العيادات الشريكة"),
    "Vaccinations certifiées": ("Certified Vaccinations", "التلقيحات المعتمدة"),
    "Comment fonctionne AniCare pour l'éleveur ?": (
        "How Does AniCare Work for Farmers?",
        "كيف تعمل منصة أنيكار لفائدة المربي؟",
    ),
    "Enregistrez votre cheptel": ("Register Your Herd", "سجّل قطيعك"),
    "Créez votre compte éleveur, rattachez votre exploitation à la clinique de votre wilaya et ajoutez vos bovins, ovins, caprins ou camelins.": (
        "Create your farmer account, link your holding to your Wilaya clinic, and add your cattle, sheep, goats, or camels.",
        "أنشئ حساب المربي الخاص بك، اربط مستثمرتك بعيادة ولايتك وأضف أبقارك أو أغنامك أو ماعزك أو إبلك.",
    ),
    "Demandez une visite vétérinaire": ("Request a Veterinary Visit", "اطلب زيارة بيطرية"),
    "Réservez un rendez-vous pour une campagne de vaccination, un contrôle sanitaire ou une urgence animale, et recevez la confirmation du vétérinaire.": (
        "Book an appointment for a vaccination campaign, health checkup, or animal emergency, and receive veterinarian confirmation.",
        "احجز موعدًا لحملة تلقيح أو فحص صحي أو حالة طارئة، وتلقَّ تأكيد الطبيب البيطري.",
    ),
    "Carnet de vaccination numérique": ("Digital Vaccination Booklet", "دفتر التلقيح الرقمي"),
    "Chaque dose administrée met automatiquement à jour votre carnet officiel avec le numéro de lot, la date de rappel et le téléchargement PDF.": (
        "Every dose administered automatically updates your official booklet with the batch number, booster date, and PDF download.",
        "كل جرعة مقدمة تحدّث تلقائيًا دفترك الرسمي برقم الدفعة وتاريخ التذكير وتنزيل PDF.",
    ),
    "Campagnes de vaccination en cours": ("Active Vaccination Campaigns", "حملات التلقيح الجارية"),
    "Cliniques vétérinaires agréées": ("Licensed Veterinary Clinics", "العيادات البيطرية المعتمدة"),
    # ---- Landing page v2 ----
    "Pour qui ?": ("Who is it for?", "لمن؟"),
    "Comment ça marche": ("How it works", "كيف يعمل"),
    "Fonctionnalités": ("Features", "الميزات"),
    "Protégez votre cheptel,": ("Protect Your Livestock,", "احمِ قطيعك،"),
    "réservez votre vétérinaire en un clic.": ("book your vet in one click.", "واحجز طبيبك البيطري بنقرة واحدة."),
    "Je suis Vétérinaire": ("I'm a Veterinarian", "أنا طبيب بيطري"),
    "Comptes validés par l'administration": ("Accounts verified by administrators", "حسابات موثقة من طرف الإدارة"),
    "Arabe & Anglais": ("Arabic & English", "العربية والإنجليزية"),
    "Fonctionne hors ligne sur le terrain": ("Works offline in the field", "يعمل دون اتصال في الميدان"),
    "Vétérinaire et éleveur avec leur cheptel": ("Veterinarian and farmer with their herd", "طبيب بيطري ومربٍّ مع قطيعهما"),
    "Rendez-vous confirmé": ("Appointment confirmed", "تم تأكيد الموعد"),
    "Demain à 09:30": ("Tomorrow at 09:30", "غدًا على الساعة 09:30"),
    "Dose enregistrée": ("Dose recorded", "تم تسجيل الجرعة"),
    "Carnet mis à jour automatiquement": ("Booklet updated automatically", "تم تحديث الدفتر تلقائيًا"),
    "Une plateforme, trois espaces": ("One platform, three workspaces", "منصة واحدة، ثلاثة فضاءات"),
    "Chaque acteur dispose d'un espace adapté à son rôle.": ("Each actor gets a workspace tailored to their role.", "لكل فاعل فضاء مخصص لدوره."),
    "Au cœur d'AniCare": ("At the heart of AniCare", "في قلب أنيكار"),
    "Éleveur": ("Farmer", "المربي"),
    "Gérez votre cheptel, demandez un vétérinaire et suivez la santé de chaque animal depuis votre téléphone.": (
        "Manage your herd, book a vet and track every animal's health from your phone.",
        "أدر قطيعك واطلب طبيبًا بيطريًا وتابع صحة كل حيوان من هاتفك.",
    ),
    "Gérer son cheptel": ("Manage your herd", "إدارة القطيع"),
    "Réserver une visite vétérinaire": ("Book a veterinary visit", "حجز زيارة بيطرية"),
    "Carnet numérique imprimable": ("Printable digital booklet", "دفتر رقمي قابل للطباعة"),
    "Recevez les demandes des éleveurs, planifiez les visites et enregistrez chaque dose administrée.": (
        "Receive farmer requests, schedule visits and record every dose administered.",
        "استقبل طلبات المربين وخطط للزيارات وسجّل كل جرعة.",
    ),
    "File de rendez-vous des éleveurs": ("Farmer appointment queue", "قائمة مواعيد المربين"),
    "Vaccination en un clic": ("One-click vaccination", "تلقيح بنقرة واحدة"),
    "Stock et rapport FP6": ("Stock & FP6 report", "المخزون وتقرير FP6"),
    "Supervisez les inscriptions, les cliniques et l'état de la plateforme dans toutes les wilayas.": (
        "Oversee registrations, clinics and platform health across all Wilayas.",
        "أشرف على التسجيلات والعيادات وحالة المنصة في كل الولايات.",
    ),
    "Suivi par wilaya": ("Wilaya-level monitoring", "المتابعة حسب الولاية"),
    "État des microservices": ("Microservices health", "حالة الخدمات المصغرة"),
    "En 3 étapes": ("In 3 steps", "في 3 خطوات"),
    "Tout ce qu'il faut pour un cheptel en bonne santé": ("Everything you need for a healthy herd", "كل ما تحتاجه لقطيع سليم"),
    "Réservation en ligne": ("Online booking", "الحجز عبر الإنترنت"),
    "Vaccination, contrôle ou urgence : le vétérinaire confirme la date et vous êtes notifié.": (
        "Vaccination, checkup or emergency: the vet confirms the date and you get notified.",
        "تلقيح أو فحص أو حالة طارئة: يؤكد الطبيب البيطري التاريخ ويصلك إشعار.",
    ),
    "Carnet sanitaire numérique": ("Digital health booklet", "الدفتر الصحي الرقمي"),
    "Historique complet des doses, numéros de lot et rappels, exportable en PDF.": (
        "Full history of doses, batch numbers and boosters, exportable as PDF.",
        "سجل كامل للجرعات وأرقام الدفعات والتذكيرات، قابل للتصدير بصيغة PDF.",
    ),
    "Mode hors ligne": ("Offline mode", "وضع عدم الاتصال"),
    "Les vaccinations saisies sans réseau sont synchronisées dès le retour de la connexion.": (
        "Vaccinations entered without network sync as soon as the connection returns.",
        "تتم مزامنة التلقيحات المسجلة دون شبكة فور عودة الاتصال.",
    ),
    "Alertes de stock": ("Stock alerts", "تنبيهات المخزون"),
    "Lots en stock faible, proches de l'expiration ou expirés signalés automatiquement.": (
        "Low-stock, near-expiry and expired batches flagged automatically.",
        "يتم التنبيه تلقائيًا إلى الدفعات منخفضة المخزون أو القريبة من انتهاء الصلاحية أو المنتهية.",
    ),
    "Bilingue arabe / anglais": ("Bilingual Arabic / English", "ثنائي اللغة عربي / إنجليزي"),
    "Interface complète en arabe (RTL) et en anglais, en un seul clic.": (
        "Full interface in Arabic (RTL) and English, one click away.",
        "واجهة كاملة بالعربية والإنجليزية بنقرة واحدة.",
    ),
    "Rapport officiel FP6": ("Official FP6 report", "تقرير FP6 الرسمي"),
    "Couverture par espèce et rapprochement des flacons, prêt à imprimer en A4.": (
        "Coverage by species and vial reconciliation, print-ready in A4.",
        "التغطية حسب النوع ومطابقة القارورات، جاهز للطباعة بحجم A4.",
    ),
    "Sur le terrain": ("In the field", "في الميدان"),
    "Aucune clinique enregistrée.": ("No clinics registered.", "لا توجد عيادات مسجلة."),
    "Prêt à protéger votre cheptel ?": ("Ready to protect your herd?", "هل أنت مستعد لحماية قطيعك؟"),
    "Créez votre compte gratuitement et rejoignez la clinique de votre wilaya.": (
        "Create your free account and join your Wilaya's clinic.",
        "أنشئ حسابك مجانًا وانضم إلى عيادة ولايتك.",
    ),
    "Plateforme de santé animale et de vaccination pour l'Algérie.": (
        "Livestock health & vaccination platform for Algeria.",
        "منصة الصحة الحيوانية والتلقيح في الجزائر.",
    ),
    "Tous droits réservés": ("All rights reserved", "جميع الحقوق محفوظة"),
    "Projet universitaire encadré par Dr. YAHIATENE": (
        "University project supervised by Dr. YAHIATENE",
        "مشروع جامعي بإشراف د. يحياتن",
    ),
    "Reverse Proxy & Load Balancer": (
        "Reverse Proxy & Load Balancer",
        "وكيل عكسي وموازن أحمال",
    ),
    "Courtage de messages asynchrone (AMQP)": (
        "Asynchronous message broker (AMQP)",
        "وسيط الرسائل غير المتزامن (AMQP)",
    ),
    "File locale": ("Local queue", "قائمة محلية"),
    "Worker Asynchrone & Notifications (RabbitMQ)": (
        "Async Worker & Notifications (RabbitMQ)",
        "معالج غير متزامن والإشعارات (RabbitMQ)",
    ),
    "File de messages asynchrone (RabbitMQ)": (
        "Asynchronous message queue (RabbitMQ)",
        "قائمة الرسائل غير المتزامنة (RabbitMQ)",
    ),
    "File :": ("Queue:", "القائمة:"),
    "Événements publiés :": ("Published events:", "الأحداث المنشورة:"),
    "Tester le flux asynchrone (RabbitMQ)": (
        "Test async pipeline (RabbitMQ)",
        "اختبار التدفق غير المتزامن (RabbitMQ)",
    ),
    "Type d'événement": ("Event type", "نوع الحدث"),
    "Source": ("Source", "المصدر"),
    "Transport": ("Transport", "النقل"),
    "Horodatage": ("Timestamp", "الطابع الزمني"),
    "Aucun événement asynchrone récent. Cliquez sur le bouton ci-dessus ou réservez un rendez-vous pour déclencher un flux RabbitMQ.": (
        "No recent async events. Click the button above or book an appointment to trigger a RabbitMQ event.",
        "لا توجد أحداث غير متزامنة حديثة. انقر على الزر أعلاه أو احجز موعدًا لتشغيل تدفق RabbitMQ.",
    ),
    "Événement asynchrone publié dans la file '%(q)s' (mode : %(d)s).": (
        "Async event published to queue '%(q)s' (mode: %(d)s).",
        "تم نشر حدث غير متزامن في القائمة '%(q)s' (الوضع: %(d)s).",
    ),
}


def write_po_and_mo(lang_code, idx):
    lc_dir = VET / "locale" / lang_code / "LC_MESSAGES"
    lc_dir.mkdir(parents=True, exist_ok=True)
    po_path = lc_dir / "django.po"
    mo_path = lc_dir / "django.mo"

    entries = {"": f"Content-Type: text/plain; charset=UTF-8\nLanguage: {lang_code}\n"}
    lines = [
        'msgid ""',
        'msgstr ""',
        '"Content-Type: text/plain; charset=UTF-8\\n"',
        f'"Language: {lang_code}\\n"',
        "",
    ]
    for msgid in sorted(TRANSLATIONS.keys()):
        msgstr = TRANSLATIONS[msgid][idx]
        entries[msgid] = msgstr
        esc_id = msgid.replace("\\", "\\\\").replace('"', '\\"')
        esc_str = msgstr.replace("\\", "\\\\").replace('"', '\\"')
        lines.append(f'msgid "{esc_id}"')
        lines.append(f'msgstr "{esc_str}"')
        lines.append("")

    po_path.write_text("\n".join(lines), encoding="utf-8")

    # Compile .mo binary
    keys = sorted(entries.keys())
    ids = strs = b""
    offs = []
    for k in keys:
        kb, vb = k.encode("utf-8"), entries[k].encode("utf-8")
        offs.append((len(ids), len(kb), len(strs), len(vb)))
        ids += kb + b"\0"
        strs += vb + b"\0"
    n = len(keys)
    keystart = 7 * 4 + 16 * n
    valstart = keystart + len(ids)
    table = [x for o1, l1, o2, l2 in offs for x in (l1, o1 + keystart)] + [
        x for o1, l1, o2, l2 in offs for x in (l2, o2 + valstart)
    ]
    out = (
        struct.pack("Iiiiiii", 0x950412DE, 0, n, 28, 28 + n * 8, 0, 0)
        + struct.pack("%di" % len(table), *table)
        + ids
        + strs
    )
    mo_path.write_bytes(out)
    print(f"Wrote and compiled {po_path} -> {mo_path} ({len(TRANSLATIONS)} strings)")


write_po_and_mo("en", 0)
write_po_and_mo("ar", 1)
