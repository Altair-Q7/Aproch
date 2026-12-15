(() => {
  function decorateLogin() {
    if (location.pathname.replace(/\/$/, '') !== '/login') return;
    const section = document.querySelector('section.for-login');
    if (!section || section.querySelector('.aproch-login-illustration')) return;

    document.body.classList.add('aproch-demo-login');
    const illustration = document.createElement('aside');
    illustration.className = 'aproch-login-illustration';
    illustration.innerHTML = `
      <p class="aproch-login-kicker">Aproch · Demo workspace</p>
      <h1>Good care starts here.</h1>
      <p class="aproch-login-description">Bookings, enquiries and UPI payments.</p>
      <div class="aproch-login-stickers" aria-hidden="true">
        <span><img src="/assets/aproch_brand/images/feature-compassionate-care.jpg" alt=""></span>
        <span><img src="/assets/aproch_brand/images/feature-personalized-support.jpg" alt=""></span>
        <span><img src="/assets/aproch_brand/images/feature-safe-confidential.jpg" alt=""></span>
      </div>`;
    section.prepend(illustration);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', decorateLogin, { once: true });
  } else {
    decorateLogin();
  }
})();
