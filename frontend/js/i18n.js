/* Bilingual (AR/EN) dictionary, report explanation translator, and purple/white theme mode manager. */
(function () {
  const LANG_KEY = "codeguard_lang";
  const THEME_KEY = "codeguard_theme";

  const I18N = {
    en: {
      brand: "CodeGuard AI",
      nav_analyze: "Analyze",
      nav_assistant: "AI Assistant",
      nav_history: "History",
      sidebar_menu: "Menu",
      sidebar_close: "Close sidebar",
      sidebar_open: "Open sidebar",
      theme_light: "Light",
      theme_dark: "Dark",
      theme_to_dark: "Dark mode",
      theme_to_light: "Light mode",
      lang_btn: "العربية",
      lang_label: "AR",
      sidebar_lines: "lines",
      account_title: "Account",
      account_manage: "Account & Switch",
      account_tab_profile: "My Account",
      account_tab_create: "Create Account",
      account_tab_switch: "Switch Account",
      account_username: "Username",
      account_email: "Email",
      account_analyses: "Saved analyses",
      account_signout: "Sign out",
      account_close: "Close",
      account_created_ok: "New account created and signed in.",
      account_created_verify_msg: "Account created! Check your email to verify your address before signing in.",
      account_switched_ok: "Signed in to the selected account.",
      account_verified_badge: "Verified",
      account_unverified_badge: "Unverified",
      // Login page
      auth_page_title: "Sign in - CodeGuard AI",
      auth_hero_title: "Catch bugs and security holes before your reviewer does.",
      auth_hero_desc: "Four agents read your Python code and explain every finding with a suggested fix. Your code is analyzed, never run.",
      auth_snippet_note: "Security: shell=True lets a crafted path run other commands.",
      auth_welcome_title: "Welcome back",
      auth_welcome_sub: "Sign in to see your analyses and history.",
      auth_register_title: "Create your account",
      auth_register_sub: "Your analyses are saved to your history.",
      auth_tab_login: "Sign in",
      auth_tab_register: "Create account",
      auth_user_or_email: "Username or email",
      auth_password: "Password",
      auth_confirm_pw: "Confirm password",
      auth_user_hint: "Letters, numbers, dot, dash, underscore.",
      auth_pw_hint: "At least 8 characters.",
      auth_pw_mismatch: "The two passwords do not match.",
      pw_show: "Show password",
      pw_hide: "Hide password",
      verify_title: "Verify your email",
      verify_sub: "We sent a verification link and 6-digit code to your email.",
      verify_email_label: "Email address",
      verify_otp_label: "Verification code (6 digits)",
      verify_otp_placeholder: "Enter 6-digit code",
      verify_btn: "Verify email",
      verify_resend_btn: "Resend verification email",
      verify_back_btn: "Back to sign in",
      verify_checking_msg: "Verifying your email...",
      verify_success_msg: "Email verified successfully. You can now sign in.",
      verify_resend_ok: "A new verification email has been sent. Check your inbox.",
      verify_need_email: "Enter your email address first.",
      // Dashboard
      dash_page_title: "Analyze - CodeGuard AI",
      dash_title: "Analyze your code",
      dash_sub: "Paste Python code or upload a .py file. Each analysis is saved to your history.",
      dash_guide_toggle: "How the explanation works",
      dash_guide_intro: "CodeGuard AI runs four static analyzers (your code is never executed) and explains every finding:",
      agent_bugs_name: "Bug Detection",
      agent_bugs_desc: "Checks syntax, undefined variables, unused imports, and logic errors using AST and Pylint.",
      agent_security_name: "Security",
      agent_security_desc: "Scans for vulnerabilities like shell=True, eval(), and hardcoded secrets using Bandit.",
      agent_quality_name: "Code Quality",
      agent_quality_desc: "Evaluates naming, docstrings, line length, and complexity, and gives a score out of 10.",
      agent_opt_name: "Optimization",
      agent_opt_desc: "Suggests cleaner Python patterns such as list comprehensions and avoiding repeated work.",
      btn_upload: "Upload .py file",
      btn_sample: "Load an example",
      btn_clear: "Clear",
      code_label: "Python code",
      code_placeholder: "Paste your Python code here",
      btn_start: "Start analysis",
      btn_analyzing: "Analyzing",
      line_single: "line",
      line_plural: "lines",
      err_py_only: "Choose a .py file.",
      err_file_size: "That file is larger than 100,000 characters.",
      err_empty_code: "Paste or upload some Python code first.",
      status_partial: "Finished with problems: ",
      status_saved: "Analysis finished and saved to your history.",
      status_not_saved: "Analysis finished (not saved to history).",
      save_history_label: "Save to history",
      btn_download: "Download report (.txt)",
      btn_open_history: "Open history",
      btn_generate_fix: "Generate Fixed Code",
      btn_generating_fix: "Generating fixed code...",
      fixed_title: "Fixed Code",
      fixed_changes_title: "Applied fixes",
      btn_download_fixed: "Download Fixed Code (.py)",
      btn_copy_fixed: "Copy code",
      fixed_copied: "Copied!",
      btn_use_fixed: "Open in editor",
      fix_failed_no_changes: "Could not generate a corrected version that resolves the detected issues.",
      // AI Assistant
      chat_page_title: "AI Assistant - CodeGuard AI",
      chat_title: "AI Assistant",
      chat_sub: "Powered by Groq. Ask programming questions, paste code, debug errors, or request explanations in Arabic or English.",
      chat_new: "New Chat",
      chat_clear: "Clear Conversation",
      chat_placeholder: "Ask a question or paste your code here...",
      chat_send: "Send",
      chat_sending: "Groq is thinking...",
      chat_hint: "Press Enter to send · Shift+Enter for a new line",
      chat_empty_title: "How can I help with your code today?",
      chat_empty_sub: "Ask about Python, FastAPI, JavaScript, HTML/CSS, SQL, Git, or cybersecurity — or paste broken code for a line-by-line fix.",
      chat_you: "You",
      chat_ai: "Groq AI",
      chat_copy: "Copy Code",
      chat_copied: "Copied!",
      chat_prompt_1: "Explain this Python code line by line",
      chat_prompt_2: "Find bugs and security issues in my code",
      chat_prompt_3: "Write a secure FastAPI endpoint with validation",
      chat_prompt_4: "How do I prevent SQL injection in Python?",
      // History page
      hist_page_title: "History - CodeGuard AI",
      hist_title: "Your history",
      hist_sub: "Every analysis you ran, newest first. Only you can see these.",
      btn_clear_all: "Clear history",
      hist_empty: "No analyses yet.",
      hist_first_link: "Analyze your first file",
      hist_select_prompt: "Select an analysis from the sidebar or list to see its full report.",
      hist_pasted: "Pasted code",
      hist_loading: "Loading...",
      hist_show_code: "Show the analyzed code",
      btn_reopen: "Open in editor",
      btn_delete: "Delete",
      confirm_delete_one: "Delete this analysis from your history?",
      confirm_delete_all: "Delete your whole history? This cannot be undone.",
      chip_bugs: "bugs",
      chip_security: "security",
      chip_quality: "quality",
      chip_ideas: "ideas",
      // Report
      tab_bugs: "Bug detection",
      tab_security: "Security",
      tab_quality: "Code quality",
      tab_optimization: "Optimization",
      stat_bugs: "Bugs and warnings",
      stat_security: "Security issues",
      stat_quality: "Quality score",
      stat_optimization: "Optimization ideas",
      reco_title: "Recommendation",
      report_line: "Line",
      report_suggestion: "Suggestion:",
      report_agent_failed: "This agent could not finish:",
      report_no_findings: "No findings within the scope of this tool.",
      report_na: "N/A",
      report_score_aria: "Quality score {score} out of 10",
      // Errors
      err_network: "Cannot reach the server. Check that the backend is running.",
      err_relogin: "Please sign in again.",
      err_generic: "Something went wrong",
      err_wrong_creds: "Wrong username/email or password.",
      err_duplicate_user: "That username or email is already registered.",
    },
    ar: {
      brand: "CodeGuard AI",
      nav_analyze: "تحليل الكود",
      nav_assistant: "المساعد الذكي",
      nav_history: "السجل الكامل",
      sidebar_lines: "سطر",
      sidebar_menu: "القائمة",
      sidebar_close: "إغلاق القائمة",
      sidebar_open: "فتح القائمة",
      theme_light: "فاتح",
      theme_dark: "داكن",
      theme_to_dark: "الوضع الداكن",
      theme_to_light: "الوضع الفاتح",
      lang_btn: "English",
      lang_label: "EN",
      account_title: "الحساب",
      account_manage: "إدارة الحساب",
      account_tab_profile: "حسابي",
      account_tab_create: "إنشاء حساب جديد",
      account_tab_switch: "تبديل الحساب",
      account_username: "اسم المستخدم",
      account_email: "البريد الإلكتروني",
      account_analyses: "التحليلات المحفوظة",
      account_signout: "تسجيل الخروج",
      account_close: "إغلاق",
      account_created_ok: "تم إنشاء الحساب الجديد وتسجيل الدخول بنجاح.",
      account_created_verify_msg: "تم إنشاء الحساب! افحص بريدك الإلكتروني لتأكيد عنوانك قبل تسجيل الدخول.",
      account_switched_ok: "تم تسجيل الدخول إلى الحساب المحدد.",
      account_verified_badge: "مُفعّل",
      account_unverified_badge: "غير مُفعّل",
      // Login page
      auth_page_title: "تسجيل الدخول - CodeGuard AI",
      auth_hero_title: "اكتشف الأخطاء والثغرات الأمنية قبل مراجع الكود.",
      auth_hero_desc: "أربعة محللات ذكية تقرأ كود بايثون الخاص بك وتشرح كل مشكلة مع اقتراح الحل المناسب. يتم تحليل الكود فقط دون تشغيله.",
      auth_snippet_note: "أمان: استخدام shell=True يسمح بتنفيذ أوامر أخرى إذا تم تمرير مسار مُعدّل.",
      auth_welcome_title: "مرحبًا بعودتك",
      auth_welcome_sub: "سجّل الدخول لعرض تحليلاتك وسجلك السابق.",
      auth_register_title: "إنشاء حساب جديد",
      auth_register_sub: "يتم حفظ جميع تحليلاتك في حسابك الشخصي.",
      auth_tab_login: "تسجيل الدخول",
      auth_tab_register: "إنشاء حساب",
      auth_user_or_email: "اسم المستخدم أو البريد الإلكتروني",
      auth_password: "كلمة المرور",
      auth_confirm_pw: "تأكيد كلمة المرور",
      auth_user_hint: "أحرف، أرقام، نقطة، شرطة، أو شرطة سفلية.",
      auth_pw_hint: "8 أحرف على الأقل.",
      auth_pw_mismatch: "كلمتا المرور غير متطابقتين.",
      pw_show: "إظهار كلمة المرور",
      pw_hide: "إخفاء كلمة المرور",
      verify_title: "تأكيد البريد الإلكتروني",
      verify_sub: "أرسلنا رابط تفعيل ورمز تحقق من 6 أرقام إلى بريدك الإلكتروني.",
      verify_email_label: "البريد الإلكتروني",
      verify_otp_label: "رمز التحقق (6 أرقام)",
      verify_otp_placeholder: "أدخل الرمز المكون من 6 أرقام",
      verify_btn: "تأكيد البريد الإلكتروني",
      verify_resend_btn: "إعادة إرسال رابط التفعيل",
      verify_back_btn: "العودة لتسجيل الدخول",
      verify_checking_msg: "جارٍ التحقق من بريدك الإلكتروني...",
      verify_success_msg: "تم تأكيد البريد الإلكتروني بنجاح. يمكنك تسجيل الدخول الآن.",
      verify_resend_ok: "تم إرسال رسالة تفعيل جديدة. يرجى فحص بريدك الإلكتروني.",
      verify_need_email: "يرجى إدخال البريد الإلكتروني أولًا.",
      // Dashboard
      dash_page_title: "تحليل الكود - CodeGuard AI",
      dash_title: "حلّل كود بايثون الخاص بك",
      dash_sub: "الصق كود Python أو ارفع ملف ‎.py. يتم حفظ كل تحليل تلقائيًا في سجلك.",
      dash_guide_toggle: "شرح آلية التحليل (عربي / إنجليزي)",
      dash_guide_intro: "يقوم CodeGuard AI بتشغيل أربعة محللات ثابتة (لا يتم تنفيذ الكود أبدًا) ويشرح كل نتيجة بالتفصيل:",
      agent_bugs_name: "اكتشاف الأخطاء",
      agent_bugs_desc: "يفحص أخطاء الصياغة، المتغيرات غير المعرّفة، الاستيرادات غير المستخدمة، والأخطاء المنطقية عبر AST و Pylint.",
      agent_security_name: "الأمان",
      agent_security_desc: "يبحث عن الثغرات مثل shell=True و eval() وكلمات المرور المكتوبة داخل الكود عبر Bandit.",
      agent_quality_name: "جودة الكود",
      agent_quality_desc: "يقيّم التسمية، التوثيق (Docstrings)، طول الأسطر، والتعقيد ويعطي تقييمًا من 10.",
      agent_opt_name: "التحسين",
      agent_opt_desc: "يقترح أنماط بايثون أسرع وأوضح مثل List Comprehension وتجنب استدعاء الدوال المتكرر.",
      btn_upload: "رفع ملف ‎.py",
      btn_sample: "تحميل مثال",
      btn_clear: "مسح",
      code_label: "كود بايثون",
      code_placeholder: "الصق كود بايثون هنا...",
      btn_start: "بدء التحليل",
      btn_analyzing: "جارٍ التحليل",
      line_single: "سطر",
      line_plural: "أسطر",
      err_py_only: "يرجى اختيار ملف بامتداد ‎.py فقط.",
      err_file_size: "حجم الملف يتجاوز 100,000 حرف.",
      err_empty_code: "الصق أو ارفع كود بايثون أولًا.",
      status_partial: "اكتمل التحليل مع بعض الملاحظات: ",
      status_saved: "اكتمل التحليل وتم حفظه في سجلك.",
      status_not_saved: "اكتمل التحليل (بدون حفظه في السجل).",
      save_history_label: "حفظ في السجل",
      btn_download: "تحميل التقرير (.txt)",
      btn_open_history: "فتح السجل الكامل",
      btn_generate_fix: "توليد الكود المصحّح",
      btn_generating_fix: "جارٍ توليد الكود المصحّح...",
      fixed_title: "الكود بعد التصحيح",
      fixed_changes_title: "التصحيحات المطبّقة",
      btn_download_fixed: "تحميل الكود المصحّح (.py)",
      btn_copy_fixed: "نسخ الكود",
      fixed_copied: "تم النسخ!",
      btn_use_fixed: "فتح في المحرر",
      fix_failed_no_changes: "تعذر توليد نسخة مصحّحة تعالج المشاكل المكتشفة.",
      // AI Assistant
      chat_page_title: "المساعد الذكي - CodeGuard AI",
      chat_title: "المساعد الذكي (AI Assistant)",
      chat_sub: "مدعوم بـ Groq. اسأل في البرمجة، الصق الكود، اكتشف الأخطاء، أو اطلب شرحًا سطرًا بسطر بالعربية أو الإنجليزية.",
      chat_new: "محادثة جديدة",
      chat_clear: "مسح المحادثة",
      chat_placeholder: "اكتب سؤالك أو الصق الكود هنا...",
      chat_send: "إرسال",
      chat_sending: "جارٍ التفكير والرد من Groq...",
      chat_hint: "اضغط Enter للإرسال · Shift+Enter لسطر جديد",
      chat_empty_title: "كيف يمكنني مساعدتك في البرمجة اليوم؟",
      chat_empty_sub: "اسأل عن بايثون، FastAPI، جافاسكريبت، HTML/CSS، SQL، Git، أو الأمن السيبراني — أو الصق كودًا به أخطاء لتصحيحه وشرحه.",
      chat_you: "أنت",
      chat_ai: "Groq AI",
      chat_copy: "نسخ الكود",
      chat_copied: "تم النسخ!",
      chat_prompt_1: "اشرح لي كود بايثون سطرًا بسطر",
      chat_prompt_2: "اكتشف الأخطاء والثغرات الأمنية في الكود وصحّحه",
      chat_prompt_3: "اكتب Endpoint آمن في FastAPI مع التحقق من المدخلات",
      chat_prompt_4: "كيف أحمي الكود من ثغرة SQL Injection في بايثون؟",
      // History page
      hist_page_title: "السجل - CodeGuard AI",
      hist_title: "سجل تحليلاتك",
      hist_sub: "كل التحليلات التي أجريتها، مرتبة من الأحدث. لا يراها غيرك.",
      btn_clear_all: "مسح السجل بالكامل",
      hist_empty: "لا توجد تحليلات بعد.",
      hist_first_link: "حلّل أول ملف لك الآن",
      hist_select_prompt: "اختر تحليلًا من القائمة الجانبية أو من السجل لعرض تقريره الكامل.",
      hist_pasted: "كود ملصوق",
      hist_loading: "جارٍ التحميل...",
      hist_show_code: "عرض الكود الذي تم تحليله",
      btn_reopen: "فتح في المحرر",
      btn_delete: "حذف",
      confirm_delete_one: "هل تريد حذف هذا التحليل من سجلك؟",
      confirm_delete_all: "هل تريد حذف السجل بالكامل؟ لا يمكن التراجع عن ذلك.",
      chip_bugs: "أخطاء",
      chip_security: "أمان",
      chip_quality: "جودة",
      chip_ideas: "تحسينات",
      // Report
      tab_bugs: "اكتشاف الأخطاء",
      tab_security: "الأمان",
      tab_quality: "جودة الكود",
      tab_optimization: "التحسين",
      stat_bugs: "الأخطاء والتحذيرات",
      stat_security: "مشاكل الأمان",
      stat_quality: "تقييم الجودة",
      stat_optimization: "أفكار التحسين",
      reco_title: "التوصيات والخلاصة",
      report_line: "سطر",
      report_suggestion: "الاقتراح:",
      report_agent_failed: "تعذر إكمال عمل هذا المحلل:",
      report_no_findings: "لم يتم العثور على ملاحظات ضمن نطاق هذه الأداة.",
      report_na: "غير متاح",
      report_score_aria: "تقييم الجودة {score} من 10",
      // Errors
      err_network: "تعذر الاتصال بالخادم. تأكد من تشغيل الـ Backend.",
      err_relogin: "يرجى تسجيل الدخول مرة أخرى.",
      err_generic: "حدث خطأ غير متوقع",
      err_wrong_creds: "اسم المستخدم/البريد أو كلمة المرور غير صحيحة.",
      err_duplicate_user: "اسم المستخدم أو البريد الإلكتروني مسجل بالفعل.",
    },
  };

  const SEVERITY_AR = {
    high: "عالي",
    error: "خطأ",
    medium: "متوسط",
    warning: "تحذير",
    low: "منخفض",
    info: "معلومة",
    unknown: "غير معروف",
  };

  const ISSUE_TITLE_AR = {
    "Syntax Error": "خطأ في صياغة الكود (Syntax Error)",
    "Analysis Error": "خطأ أثناء التحليل",
    "Pylint Error": "خطأ في أداة Pylint",
    "Scanner Error": "خطأ في الفاحص الأمني",
    "Analysis Timeout": "انتهت مهلة التحليل",
    "Output Parsing Error": "خطأ في قراءة مخرجات التحليل",
    "Scanner Not Found": "أداة Bandit غير مثبّتة",
    "Invalid Scanner Output": "مخرجات غير صالحة من Bandit",
    "Unexpected Error": "خطأ غير متوقع",
    "invalid-name": "تسمية غير متوافقة مع المعايير (invalid-name)",
    "unused-variable": "متغير غير مستخدم (unused-variable)",
    "unused-import": "استيراد غير مستخدم (unused-import)",
    "undefined-variable": "متغير غير معرّف (undefined-variable)",
    "redefined-outer-name": "إعادة تعريف اسم خارجي (redefined-outer-name)",
    "missing-module-docstring": "توثيق الملف مفقود (missing-module-docstring)",
    "missing-function-docstring": "توثيق الدالة مفقود (missing-function-docstring)",
    "missing-class-docstring": "توثيق الفئة مفقود (missing-class-docstring)",
    "line-too-long": "السطر طويل جدًا (line-too-long)",
    "trailing-whitespace": "مسافات زائدة في نهاية السطر",
    "missing-final-newline": "سطر فارغ مفقود في نهاية الملف",
    "multiple-statements": "أكثر من تعليمة في سطر واحد",
    "too-many-arguments": "عدد معاملات الدالة كبير جدًا",
    "too-many-locals": "عدد المتغيرات المحلية كبير جدًا",
    "bare-except": "استخدام except بدون تحديد نوع الخطأ",
    "unreachable": "كود لا يمكن الوصول إليه (unreachable)",
    "mutable-default-argument": "قيمة افتراضية قابلة للتغيير (مثل [] أو {})",
    "high-complexity": "تعقيد برمجي مرتفع",
    "Constant expression": "تعبير ثابت يمكن حسابه مسبقًا",
    "Loop append to list comprehension": "تحويل حلقة append إلى List Comprehension",
    "Repeated pure call": "استدعاء متكرر لنفس العملية",
    "subprocess_popen_with_shell_equals_true": "استخدام subprocess مع shell=True",
    "start_process_with_a_shell": "تشغيل عملية عبر الـ Shell",
    "start_process_with_partial_path": "تشغيل عملية بمسار جزئي غير كامل",
    "subprocess_without_shell_equals_true": "استخدام subprocess بدون shell=True (مراجعة الأمان)",
    "blacklist": "دالة خطرة (مثل eval أو exec)",
    "eval": "استخدام eval() غير الآمن",
    "hardcoded_password_string": "كلمة مرور أو سر مكتوب مباشرة في الكود",
    "import_subprocess": "استيراد مكتبة subprocess",
  };

  const SUGGESTION_AR = {
    "Fix the syntax error before analyzing the code.": "أصلح خطأ الصياغة (Syntax Error) قبل تحليل الكود.",
    "Fix the Python syntax error before security analysis.": "أصلح خطأ صياغة بايثون قبل إجراء الفحص الأمني.",
    "Fix the syntax error first, then run the optimization analysis again": "أصلح خطأ الصياغة أولًا ثم أعد تشغيل تحليل التحسينات.",
    "Remove the unused variable or use it in your code.": "احذف المتغير غير المستخدم أو استخدمه داخل الكود.",
    "Define the variable before using it.": "عرّف المتغير قبل استخدامه.",
    "Remove the unused import.": "احذف جملة الاستيراد غير المستخدمة.",
    "Use a different variable name.": "استخدم اسم متغير مختلفًا لتجنب التعارض.",
    "Check the function name or define the function.": "تحقق من اسم الدالة أو قم بتعريفها.",
    "Review this issue and fix the reported problem.": "راجع هذه الملاحظة وأصلح المشكلة المذكورة.",
    "Use a descriptive name that follows Python naming conventions (snake_case for variables/functions and PascalCase for classes).": "استخدم اسمًا وصفيًا يتبع معايير بايثون (snake_case للمتغيرات والدوال، و PascalCase للفئات).",
    "Remove the variable if it is unnecessary, or use it where its value is needed.": "احذف المتغير إذا لم يكن ضروريًا، أو استخدمه في المكان المناسب.",
    "Remove the import if it is not needed.": "احذف الاستيراد إذا لم تعد بحاجة إليه.",
    "Add a module-level docstring explaining the purpose of this file.": "أضف نص توثيق (Docstring) في أعلى الملف يوضح الغرض منه.",
    "Add a docstring explaining what the function does, its parameters, and its return value.": "أضف نص توثيق (Docstring) يشرح وظيفة الدالة ومعاملاتها والقيمة المُرجعة.",
    "Add a docstring explaining the purpose and responsibility of the class.": "أضف نص توثيق (Docstring) يوضح غرض الفئة (Class) ومسؤوليتها.",
    "Split the line into shorter, readable lines (commonly up to 79 characters).": "قسّم السطر إلى أسطر أقصر وأسهل في القراءة (عادة حتى 79 حرفًا).",
    "Remove unnecessary spaces or tabs from the end of the line.": "احذف المسافات أو علامات الجدولة الزائدة من نهاية السطر.",
    "Add a newline at the end of the file.": "أضف سطرًا جديدًا فارغًا في نهاية الملف.",
    "Put each statement on its own line to improve readability.": "ضع كل تعليمة برمجية في سطر مستقل لتحسين قابلية القراءة.",
    "Reduce the number of function parameters or group related values into a suitable object.": "قلّل عدد معاملات الدالة أو جمّع القيم المترابطة في كائن أو قاموس واحد.",
    "Break the function into smaller functions or reduce the number of local variables.": "قسّم الدالة إلى دوال أصغر أو قلّل عدد المتغيرات المحلية.",
    "Catch a specific exception instead of using a bare except clause.": "التقط نوع استثناء محددًا (مثل ValueError) بدلًا من except العامة.",
    "Remove or move code that appears after a return, raise, break, or continue statement.": "احذف أو انقل الكود الذي يأتي بعد return أو raise أو break أو continue لأنه لن يُنفذ.",
    "Avoid mutable default values such as [] or {}. Use None and create the object inside the function.": "تجنّب القيم الافتراضية القابلة للتغيير مثل [] أو {}. استخدم None وأنشئ الكائن داخل الدالة.",
    "Simplify the function by extracting helper functions and reducing nested conditions and branches.": "بسّط الدالة عبر استخراج دوال مساعدة وتقليل التفرعات والشروط المتداخلة.",
    "Review this code and improve it according to Python best practices.": "راجع هذا الجزء وحسّنه وفق أفضل ممارسات بايثون.",
    "Avoid shell=True when possible. Use subprocess arguments as a list.": "تجنب استخدام shell=True قدر الإمكان، ومرّر وسائط الأمر كقائمة (List) لـ subprocess.",
    "Avoid eval() with untrusted input. Use ast.literal_eval() for safe literal parsing when appropriate.": "تجنب eval() مع المدخلات غير الموثوقة، واستخدم ast.literal_eval() عند الحاجة.",
    "Avoid hardcoded passwords or secrets. Use environment variables or a secure secrets manager.": "تجنب كتابة كلمات المرور أو الأسرار داخل الكود، واستخدم متغيرات البيئة.",
    "Review subprocess usage and make sure process execution is necessary and safely handled.": "راجع استخدام subprocess وتأكد من أن تنفيذ العمليات ضروري ومؤمّن بالكامل.",
    "Use a trusted executable path instead of relying on a partial executable path.": "استخدم مسارًا كاملًا وموثوقًا للملف التنفيذي بدلًا من المسار الجزئي.",
    "Review the subprocess command and ensure all arguments are safely controlled.": "راجع أمر subprocess وتأكد من التحقق من جميع المعاملات بأمان.",
    "Avoid starting processes through a shell when a safer alternative is available.": "تجنب تشغيل العمليات عبر الـ Shell عند توفر بديل أكثر أمانًا.",
    "Review this code pattern and follow secure Python programming practices.": "راجع نمط الكود هذا واتبع ممارسات البرمجة الآمنة في بايثون.",
    "Consider writing the computed value directly if it fits the context (or keep the expression if it makes the intent clearer)": "يمكنك كتابة القيمة المحسوبة مباشرة إذا كان ذلك مناسبًا للسياق (أو الإبقاء على التعبير إذا كان أوضح).",
  };

  function getLang() {
    const saved = localStorage.getItem(LANG_KEY);
    return saved === "ar" ? "ar" : "en";
  }

  function setLang(lang) {
    const next = lang === "ar" ? "ar" : "en";
    localStorage.setItem(LANG_KEY, next);
    applyLang(next);
    window.dispatchEvent(new CustomEvent("codeguard:lang", { detail: next }));
    return next;
  }

  function toggleLang() {
    return setLang(getLang() === "ar" ? "en" : "ar");
  }

  function applyLang(lang = getLang()) {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  }

  function getTheme() {
    const saved = localStorage.getItem(THEME_KEY);
    return saved === "dark" ? "dark" : "light";
  }

  function setTheme(theme) {
    const next = theme === "dark" ? "dark" : "light";
    localStorage.setItem(THEME_KEY, next);
    applyTheme(next);
    window.dispatchEvent(new CustomEvent("codeguard:theme", { detail: next }));
    return next;
  }

  function toggleTheme() {
    return setTheme(getTheme() === "dark" ? "light" : "dark");
  }

  function applyTheme(theme = getTheme()) {
    document.documentElement.setAttribute("data-theme", theme);
  }

  function t(key) {
    const lang = getLang();
    return (I18N[lang] && I18N[lang][key]) || I18N.en[key] || key;
  }

  function translateSeverity(sev) {
    if (getLang() !== "ar") return sev || "Info";
    const k = String(sev || "info").toLowerCase();
    return SEVERITY_AR[k] || sev;
  }

  function translateDescription(desc) {
    if (getLang() !== "ar" || !desc) return desc;
    const s = String(desc);
    let m;
    if ((m = s.match(/^Unused variable '(.+)'$/))) {
      return `المتغير '${m[1]}' تم تعريفه ولم يُستخدم.`;
    }
    if ((m = s.match(/^Undefined variable '(.+)'$/))) {
      return `المتغير '${m[1]}' مستخدم قبل تعريفه.`;
    }
    if ((m = s.match(/^Unused (.+) imported from (.+)$/))) {
      return `تم استيراد '${m[1]}' من ${m[2]} دون استخدامه.`;
    }
    if ((m = s.match(/^Unused import (.+)$/))) {
      return `الاستيراد '${m[1]}' غير مستخدم.`;
    }
    if (/Missing module docstring/i.test(s)) {
      return "يفتقر هذا الملف إلى تعليق توثيقي (Docstring) في بدايته يوضح وظيفته.";
    }
    if (/Missing function or method docstring/i.test(s)) {
      return "تفتقر هذه الدالة إلى نص توثيقي (Docstring) يشرح عملها.";
    }
    if (/Missing class docstring/i.test(s)) {
      return "تفتقر هذه الفئة (Class) إلى نص توثيقي (Docstring).";
    }
    if (/Final newline missing/i.test(s)) {
      return "ينقص الملف سطر فارغ في نهايته.";
    }
    if (/Trailing whitespace/i.test(s)) {
      return "توجد مسافات فارغة زائدة في نهاية هذا السطر.";
    }
    if (/subprocess call with shell=True identified/i.test(s)) {
      return "تم رصد استدعاء subprocess مع shell=True، مما يشكل خطر حقن أوامر (Command Injection).";
    }
    if (/Consider possible security implications associated with the subprocess module/i.test(s)) {
      return "يرجى مراجعة الجوانب الأمنية المحتملة لاستخدام مكتبة subprocess.";
    }
    if (/Starting a process with a partial executable path/i.test(s)) {
      return "يتم تشغيل العملية بمسار جزئي غير محدد بالكامل، مما قد يسمح باستبدال الملف التنفيذي.";
    }
    if ((m = s.match(/^'(.+)' always evaluates to the same value \((.+)\)$/))) {
      return `التعبير '${m[1]}' ينتج دائمًا نفس القيمة الثابتة (${m[2]}).`;
    }
    if (/Appending to .* inside a loop/i.test(s)) {
      return "إضافة العناصر داخل حلقة تكرار عبر append يمكن اختصارها بـ List Comprehension لسرعة ووضوح أكبر.";
    }
    if (/is called multiple times/i.test(s)) {
      return "يتم استدعاء هذه العملية الصافية أكثر من مرة على نفس القيمة؛ يمكن حفظ النتيجة في متغير.";
    }
    return s;
  }

  function translateRecommendation(note) {
    if (getLang() !== "ar") return note;
    const s = String(note || "");
    if (s.startsWith("Some agents could not finish")) {
      return "تعذر إكمال عمل بعض المحللات، لذا فإن هذه الأجزاء غير مشمولة في هذا التقرير.";
    }
    if (s.startsWith("High severity security findings were detected")) {
      return "تم اكتشاف ثغرات أمنية عالية الخطورة. راجعها وأصلحها قبل استخدام هذا الكود.";
    }
    if (s.startsWith("Review the security findings")) {
      return "راجع الملاحظات الأمنية المذكورة؛ ليس كل تنبيه بالضرورة ثغرة مؤكدة لكنه يحتاج فحصًا.";
    }
    if (s === "Fix the reported bugs and warnings first.") {
      return "ابدأ بإصلاح الأخطاء والتحذيرات المُبلغ عنها أولًا.";
    }
    if (s === "Optimization suggestions are optional improvements.") {
      return "اقتراحات التحسين هي تحسينات اختيارية لرفع الأداء والوضوح.";
    }
    if (s.startsWith("The code quality score is low")) {
      return "درجة جودة الكود منخفضة؛ يُنصح بتحسين أسماء المتغيرات وإضافة التوثيق (Docstrings).";
    }
    if (s.startsWith("No issues were found within the scope of these tools")) {
      return "لم يتم العثور على مشاكل ضمن نطاق هذه الأدوات. هذا لا يضمن خلو الكود تمامًا من الأخطاء أو الثغرات.";
    }
    return s;
  }

  function translateIssue(item) {
    if (getLang() !== "ar") {
      return {
        issue: item.issue,
        severity: item.severity || "Info",
        description: item.description,
        suggestion: item.suggestion,
      };
    }
    return {
      issue: ISSUE_TITLE_AR[item.issue] || item.issue,
      severity: translateSeverity(item.severity),
      description: translateDescription(item.description),
      suggestion: SUGGESTION_AR[item.suggestion] || item.suggestion,
    };
  }

  function translateBackendError(msg) {
    if (getLang() !== "ar" || !msg) return msg;
    if (msg === "Wrong username/email or password.") return t("err_wrong_creds");
    if (msg === "That username or email is already registered.") return t("err_duplicate_user");
    if (msg === "Paste or upload some Python code first.") return t("err_empty_code");
    if (msg === "Please verify your email address before signing in.") return "يرجى تأكيد بريدك الإلكتروني قبل تسجيل الدخول.";
    if (msg === "Please verify your email address before accessing this feature.") return "يرجى تأكيد بريدك الإلكتروني قبل الوصول إلى هذه الميزة.";
    if (msg === "Invalid verification token.") return "رابط أو رمز التحقق غير صالح.";
    if (msg === "This verification token has already been used.") return "تم استخدام رابط التحقق هذا مسبقًا.";
    if (msg === "This verification token has expired. Please request a new one.") return "انتهت صلاحية رابط التحقق. يرجى طلب رابط جديد.";
    if (msg === "Invalid verification code or email.") return "رمز التحقق أو البريد الإلكتروني غير صحيح.";
    if (msg === "Invalid verification code.") return "رمز التحقق غير صحيح.";
    if (msg === "This verification code has already been used. Please request a new one.") return "تم استخدام رمز التحقق هذا مسبقًا. يرجى طلب رمز جديد.";
    if (msg === "This verification code has expired. Please request a new one.") return "انتهت صلاحية رمز التحقق. يرجى طلب رمز جديد.";
    if (msg === "Too many invalid attempts. Please request a new verification email.") return "تم تجاوز عدد المحاولات الخاطئة. يرجى طلب رسالة تحقق جديدة.";
    if (msg === "This email address is already verified.") return "هذا البريد الإلكتروني مؤكّد بالفعل.";
    if (msg === "Too many verification email requests. Please try again later.") return "تم تجاوز الحد المسموح لإعادة الإرسال. يرجى المحاولة لاحقًا.";
    if (msg.startsWith("Please wait ") && msg.includes("seconds before requesting another verification email.")) {
      const m = msg.match(/Please wait (\d+)/);
      return m ? `يرجى الانتظار ${m[1]} ثانية قبل طلب رسالة تحقق أخرى.` : msg;
    }
    return msg;
  }

  // Apply immediately on load to avoid visual flicker
  applyTheme();
  applyLang();

  window.cgI18n = {
    getLang,
    setLang,
    toggleLang,
    getTheme,
    setTheme,
    toggleTheme,
    t,
    translateSeverity,
    translateIssue,
    translateRecommendation,
    translateBackendError,
  };
})();
