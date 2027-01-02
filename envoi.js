/* SH Développement : envoi des demandes d'estimation, avec secours par e-mail.
   Le formulaire part vers notre service d'envoi (sh-formulaires) sans quitter la page. Si le service est en panne
   ou ne répond pas en 20 secondes, le visiteur garde sa saisie et peut appeler ou
   envoyer sa demande par e-mail, déjà remplie. Sans JavaScript, l'envoi classique reste actif. */
(function () {
  'use strict';
  if (!window.fetch || !window.FormData) return;
  var MAIL = 'contact@sh-developpement.fr', DELAI = 20000;

  function resume(f) {
    var lignes = [];
    new FormData(f).forEach(function (v, n) {
      if (n.charAt(0) === '_' || n === 'consentement' || typeof v !== 'string' || !v.trim()) return;
      lignes.push(n + ' : ' + v.trim());
    });
    return lignes.join('\r\n');
  }

  function lien(texte, href) {
    var a = document.createElement('a');
    a.href = href; a.textContent = texte;
    a.style.cssText = 'font-weight:600;text-decoration:underline' + (href.indexOf('tel:') === 0 ? ';white-space:nowrap' : '');
    return a;
  }

  document.querySelectorAll('form[action="https://sh-formulaires.sh-developpement.workers.dev/envoi"]').forEach(function (f) {
    var bouton = f.querySelector('button:not([type=button])'), libelle = bouton.textContent, enCours = false;
    var info = document.createElement('p');
    info.setAttribute('role', 'status');
    info.style.cssText = 'margin:12px 0 0;font-size:15px;line-height:1.5';
    bouton.insertAdjacentElement('afterend', info);

    function pret() { enCours = false; bouton.disabled = false; bouton.style.opacity = ''; bouton.textContent = libelle; }

    f.addEventListener('submit', function (e) {
      if (e.defaultPrevented) return; // un contrôle de la page a déjà refusé l'envoi
      e.preventDefault();
      if (enCours || (f.elements._honey && f.elements._honey.value)) return;
      enCours = true; bouton.disabled = true; bouton.style.opacity = '.6'; bouton.textContent = 'Envoi en cours…'; info.textContent = '';
      var donnees = {};
      new FormData(f).forEach(function (v, n) { donnees[n] = v; });
      var arret = new AbortController(), minuterie = setTimeout(function () { arret.abort(); }, DELAI);
      fetch(f.action, {
        method: 'POST', signal: arret.signal,
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify(donnees)
      }).then(function (r) {
        return r.json().then(function (j) { if (!r.ok || String(j.success) !== 'true') throw new Error('refus'); });
      }).then(function () {
        clearTimeout(minuterie);
        location.href = f.getAttribute('data-merci') || '/merci.html';
      }).catch(function () {
        clearTimeout(minuterie); pret();
        info.textContent = 'L’envoi n’a pas abouti, votre saisie est conservée. Appelez-nous au ';
        info.appendChild(lien('06 59 32 77 10', 'tel:+33659327710'));
        info.appendChild(document.createTextNode(' ou '));
        info.appendChild(lien('envoyez votre demande par e-mail', 'mailto:' + MAIL + '?subject=' + encodeURIComponent(f.getAttribute('data-sujet') || 'Demande d’estimation') + '&body=' + encodeURIComponent(resume(f))));
        info.appendChild(document.createTextNode('\u00a0: le message est déjà rempli.'));
      });
    });
    // retour en arrière depuis la page de remerciement : bouton de nouveau actif
    window.addEventListener('pageshow', function (e) { if (e.persisted) pret(); });
  });
})();
