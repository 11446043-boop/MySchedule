/*
 * MySchedule — small progressive enhancements (the site works without JavaScript).
 * 1. Count-up animation for numbers marked with data-count
 * 2. Attendance page: live tally and "全部出席 / 全部缺席" buttons
 * 3. Success messages fade out after a few seconds
 */
(function () {
  "use strict";

  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // 1. Count-up numbers ------------------------------------------------------
  function countUp(el) {
    var target = parseInt(el.getAttribute("data-count"), 10);
    if (isNaN(target) || target <= 0 || reduceMotion) return;
    var duration = 700;
    var start = null;
    function step(time) {
      if (start === null) start = time;
      var progress = Math.min((time - start) / duration, 1);
      var eased = 1 - Math.pow(1 - progress, 3);
      el.textContent = Math.round(target * eased);
      if (progress < 1) window.requestAnimationFrame(step);
    }
    el.textContent = "0";
    window.requestAnimationFrame(step);
  }

  // 2. Attendance tally ------------------------------------------------------
  function setupAttendance(form) {
    var tallies = {};
    form.querySelectorAll("[data-tally]").forEach(function (el) {
      tallies[el.getAttribute("data-tally")] = el;
    });

    function refresh() {
      var counts = { present: 0, late: 0, absent: 0, leave: 0 };
      form.querySelectorAll('.seg input[type="radio"]:checked').forEach(function (input) {
        if (counts.hasOwnProperty(input.value)) counts[input.value] += 1;
      });
      Object.keys(tallies).forEach(function (key) {
        var el = tallies[key];
        if (el.textContent !== String(counts[key])) {
          el.textContent = counts[key];
          el.classList.remove("bump");
          void el.offsetWidth; // restart the animation
          el.classList.add("bump");
        }
      });
    }

    form.addEventListener("change", function (event) {
      if (event.target.matches('.seg input[type="radio"]')) refresh();
    });

    form.querySelectorAll("[data-mark-all]").forEach(function (button) {
      button.addEventListener("click", function () {
        var value = button.getAttribute("data-mark-all");
        form.querySelectorAll('.seg input[type="radio"][value="' + value + '"]').forEach(function (input) {
          input.checked = true;
        });
        refresh();
      });
    });

    refresh();
  }

  // 3. Auto-hide success messages (errors stay until closed) ------------------
  function autoHide(alert) {
    window.setTimeout(function () {
      alert.classList.add("is-leaving");
      window.setTimeout(function () { alert.remove(); }, 320);
    }, 6000);
  }

  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-count]").forEach(countUp);
    document.querySelectorAll("[data-attendance]").forEach(setupAttendance);
    document.querySelectorAll(".flash.alert-success").forEach(function (alert) {
      // Messages with a password stay visible so the admin can copy it.
      if (alert.textContent.indexOf("密碼") === -1) autoHide(alert);
    });
  });
})();
