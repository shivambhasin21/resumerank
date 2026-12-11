(function () {
    // Profile menu
    var menu = document.querySelector('.profile-menu');
    var toggle = document.querySelector('.profile-toggle');
    if (menu && toggle) {
        toggle.addEventListener('click', function () { menu.classList.toggle('open'); });
        document.addEventListener('click', function (e) { if (!menu.contains(e.target)) menu.classList.remove('open'); });
    }

    // Score bars fill in on load
    document.querySelectorAll('.bar b[data-w]').forEach(function (el) {
        requestAnimationFrame(function () { el.style.width = el.dataset.w + '%'; });
    });

    // Role presets fill the job description
    var presets = document.querySelectorAll('.demo-job');
    var jd = document.getElementById('job_description');
    presets.forEach(function (btn) {
        btn.addEventListener('click', function () {
            if (jd) { jd.value = btn.dataset.jobDescription; jd.focus(); }
            presets.forEach(function (b) { b.classList.remove('selected'); });
            btn.classList.add('selected');
        });
    });

    // Upload zone: show chosen files, highlight on drag
    document.querySelectorAll('.dropzone').forEach(function (zone) {
        var input = zone.querySelector('input[type=file]');
        var list = zone.parentElement.querySelector('.file-list');
        function show() {
            if (!list) return;
            list.innerHTML = '';
            Array.prototype.forEach.call(input.files, function (f) {
                var li = document.createElement('li');
                li.textContent = f.name;
                list.appendChild(li);
            });
        }
        input.addEventListener('change', show);
        ['dragenter', 'dragover'].forEach(function (ev) { zone.addEventListener(ev, function () { zone.classList.add('dragover'); }); });
        ['dragleave', 'drop'].forEach(function (ev) { zone.addEventListener(ev, function () { zone.classList.remove('dragover'); }); });
    });
})();
