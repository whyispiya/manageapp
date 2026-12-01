function editUser(user) {
  document.getElementById('user_id').value = user.id;
  document.getElementById('username').value = user.username || '';
  document.getElementById('email').value = user.email || '';
  document.getElementById('password').value = '';
  document.getElementById('username').focus();
  document.querySelector('.user-grid .panel')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
}
function clearUserForm() {
  ['user_id', 'username', 'email', 'password'].forEach(id => {
    const el = document.getElementById(id); if (el) el.value = '';
  });
}
function editProfile(row) {
  const set = (id, value) => { const el = document.getElementById(id); if (el) el.value = value || ''; };
  set('record_id', row.id); set('name', row.name); set('gender', row.gender);
  set('birth_date', row.birth_date); set('phone', row.phone); set('address', row.address);
  set('existing_photo', row.photo);
  const img = document.getElementById('photoPreview');
  const placeholder = document.getElementById('photoPlaceholder');
  if (row.photo) {
    img.src = '/uploads/' + encodeURIComponent(row.photo); img.hidden = false; placeholder.hidden = true;
  } else { img.hidden = true; placeholder.hidden = false; }
  document.getElementById('profileForm').scrollIntoView({ behavior: 'smooth', block: 'start' });
}
function resetProfile() {
  const form = document.getElementById('profileForm');
  form.reset();
  document.getElementById('record_id').value = '';
  document.getElementById('existing_photo').value = '';
  document.getElementById('photoPreview').hidden = true;
  document.getElementById('photoPlaceholder').hidden = false;
}


document.addEventListener('DOMContentLoaded', () => {
    const root = document.documentElement;
    const appShell = document.getElementById('appShell');

    /* =====================================
       THEME SYSTEM
    ===================================== */

    const themePicker = document.getElementById('themePicker');

    const availableThemes = [
        'light',
        'dark',
        'ocean',
        'violet',
        'rose',
        'amber'
    ];

    const themeColors = {
        light: '#f4f6f4',
        dark: '#151b18',
        ocean: '#edf5f8',
        violet: '#f4f1fa',
        rose: '#fbf1f2',
        amber: '#faf5e9'
    };

    function applyTheme(theme) {
        const selected = availableThemes.includes(theme)
            ? theme
            : 'light';

        root.dataset.theme = selected;

        if (themePicker) {
            themePicker.value = selected;
        }

        document.querySelector('meta[name="theme-color"]')
            ?.setAttribute('content', themeColors[selected]);
    }

    let savedTheme = 'light';

    try {
        savedTheme = localStorage.getItem('manageapp-theme') || 'light';
    } catch (_) {}

    applyTheme(savedTheme);

    themePicker?.addEventListener('change', () => {
        applyTheme(themePicker.value);

        try {
            localStorage.setItem('manageapp-theme', themePicker.value);
        } catch (_) {}
    });


    /* =====================================
       COLLAPSIBLE SIDEBAR
    ===================================== */

    const sidebar = document.getElementById('sidebar');
    const collapseButton = document.getElementById('sidebarCollapse');
    const mobileMenu = document.getElementById('mobileMenu');

    function isMobile() {
        return window.matchMedia('(max-width: 760px)').matches;
    }

    function setSidebarCollapsed(collapsed) {
        if (!appShell) return;

        appShell.classList.toggle('sidebar-collapsed', collapsed);

        collapseButton?.setAttribute(
            'aria-expanded',
            String(!collapsed)
        );

        if (collapseButton) {
            collapseButton.title = collapsed
                ? 'Expand sidebar'
                : 'Collapse sidebar';

            collapseButton.setAttribute(
                'aria-label',
                collapseButton.title
            );
        }

        try {
            localStorage.setItem(
                'manageapp-sidebar-collapsed',
                String(collapsed)
            );
        } catch (_) {}
    }

    let savedSidebar = false;

    try {
        savedSidebar =
            localStorage.getItem('manageapp-sidebar-collapsed') === 'true';
    } catch (_) {}

    setSidebarCollapsed(savedSidebar);

    collapseButton?.addEventListener('click', () => {
        const collapsed = appShell.classList.contains(
            'sidebar-collapsed'
        );

        setSidebarCollapsed(!collapsed);
    });


    /* =====================================
       MOBILE SIDEBAR
    ===================================== */

    function closeMobileSidebar() {
        sidebar?.classList.remove('show');
        appShell?.classList.remove('mobile-nav-open');

        mobileMenu?.setAttribute('aria-expanded', 'false');
    }

    mobileMenu?.addEventListener('click', () => {
        const opened = sidebar.classList.toggle('show');

        appShell?.classList.toggle('mobile-nav-open', opened);

        mobileMenu.setAttribute(
            'aria-expanded',
            String(opened)
        );
    });

    sidebar?.querySelectorAll('.primary-nav a').forEach(link => {
        link.addEventListener('click', () => {
            if (isMobile()) {
                closeMobileSidebar();
            }
        });
    });

    document.addEventListener('click', event => {
        if (
            isMobile() &&
            sidebar?.classList.contains('show') &&
            !sidebar.contains(event.target) &&
            !mobileMenu?.contains(event.target)
        ) {
            closeMobileSidebar();
        }
    });

    window.addEventListener('resize', () => {
        if (!isMobile()) {
            closeMobileSidebar();
        }
    });


    /* =====================================
       PROFILE DROPDOWN
    ===================================== */

    const profileTrigger = document.getElementById('profileTrigger');
    const profileDropdown = document.getElementById('profileDropdown');
    const profileWrapper = document.getElementById(
        'profileDropdownWrapper'
    );

    function closeProfileDropdown() {
        if (!profileDropdown || !profileTrigger) return;

        profileDropdown.hidden = true;

        profileTrigger.setAttribute('aria-expanded', 'false');
    }

    function toggleProfileDropdown() {
        if (!profileDropdown || !profileTrigger) return;

        const opening = profileDropdown.hidden;

        profileDropdown.hidden = !opening;

        profileTrigger.setAttribute(
            'aria-expanded',
            String(opening)
        );
    }

    profileTrigger?.addEventListener(
        'click',
        toggleProfileDropdown
    );

    document.addEventListener('click', event => {
        if (
            profileWrapper &&
            !profileWrapper.contains(event.target)
        ) {
            closeProfileDropdown();
        }
    });

    document.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
            closeProfileDropdown();
            closeMobileSidebar();
        }
    });


    /* =====================================
       PROFILE PHOTO PREVIEW
    ===================================== */

    const photoInput = document.getElementById('photo_file');

    photoInput?.addEventListener('change', () => {
        const file = photoInput.files?.[0];

        if (!file) return;

        if (!file.type.startsWith('image/')) {
            alert('File harus berupa gambar.');
            photoInput.value = '';
            return;
        }

        if (file.size > 5 * 1024 * 1024) {
            alert('Ukuran foto maksimal 5 MB.');
            photoInput.value = '';
            return;
        }

        const reader = new FileReader();

        reader.onload = event => {
            const img = document.getElementById('photoPreview');
            const placeholder = document.getElementById(
                'photoPlaceholder'
            );

            if (img) {
                img.src = event.target.result;
                img.hidden = false;
            }

            if (placeholder) {
                placeholder.hidden = true;
            }
        };

        reader.readAsDataURL(file);
    });

});

