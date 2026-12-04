// Aplica o tema escolhido antes da primeira pintura, para não piscar. Carregado sem defer.
try {
  var t = localStorage.getItem('tema');
  if (t === 'claro' || t === 'escuro') document.documentElement.dataset.tema = t;
} catch (e) {}
