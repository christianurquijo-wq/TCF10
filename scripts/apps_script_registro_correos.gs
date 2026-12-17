const CONFIG = {
  FECHA_INICIO: '2026-11-01',
  PESTANA: 'CORREOS',
  PESTANA_BITACORA: 'BITACORA',

  DOMINIOS_INTERNOS: ['kuepa.com', 'kuepa.edu.co', 'agenciaatenea.gov.co', 'google.com', 'googlemail.com'],
  MINUTOS_MAX: 4.5,
  POR_PAGINA: 100,
  DIAS_REPASO: 2,
  PAUSA_MS: 80,
  REINTENTOS: 5,
  MAX_CELDA: 45000,
};

const ENCABEZADOS = ['Fecha', 'ID Gmail', 'Message-ID', 'ID hilo', 'Tipo', 'De (correo)', 'De (nombre)', 'Para',
  'CC', 'CCO', 'Asunto', 'Etiquetas', 'Responde a (Message-ID)', 'Rebote: destinatario', 'Rebote: tipo',
  'Rebote: motivo', 'Correos externos', 'Registrado'];
const CABECERAS = ['From', 'To', 'Cc', 'Bcc', 'Subject', 'Message-ID', 'In-Reply-To', 'X-Failed-Recipients'];
const DIA_MS = 24 * 3600 * 1000;
const UTC_BOGOTA_MS = 5 * 3600 * 1000;
const PROP_CURSOR = 'CURSOR_CORREOS';
const RE_CORREO = /[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+/g;
const RE_CUOTA = /quota|rate ?limit|too many|429|userRateLimitExceeded/i;

class SinCuota extends Error {}
let FIN_DURO_ = Infinity;

function gmail_(fn) {
  for (let intento = 0; ; intento++) {
    try {
      return fn();
    } catch (e) {
      if (!RE_CUOTA.test(String(e && e.message || e))) throw e;
      const espera = 4000 * Math.pow(2, intento);
      if (intento >= CONFIG.REINTENTOS || Date.now() + espera > FIN_DURO_) throw new SinCuota(String(e.message || e));
      Utilities.sleep(espera);
    }
  }
}

function onOpen() {
  SpreadsheetApp.getUi().createMenu('Correos TCF10')
    .addItem('Sincronizar ahora', 'sincronizar')
    .addItem('Configurar (pestañas y activador)', 'configurar')
    .addItem('Volver a recorrer desde la fecha de inicio', 'reiniciarCursor')
    .addToUi();
}

function configurar() {
  const libro = SpreadsheetApp.getActiveSpreadsheet();
  libro.setSpreadsheetTimeZone('America/Bogota');
  hoja_(CONFIG.PESTANA, ENCABEZADOS);
  hoja_(CONFIG.PESTANA_BITACORA, ['Fecha', 'Filas nuevas', 'Siguiente día pendiente', 'Estado', 'Detalle']);
  const existe = ScriptApp.getProjectTriggers().some(t => t.getHandlerFunction() === 'sincronizar');
  if (!existe) ScriptApp.newTrigger('sincronizar').timeBased().everyHours(1).create();
  sincronizar();
}

function reiniciarCursor() {
  PropertiesService.getScriptProperties().deleteProperty(PROP_CURSOR);
}

function hoja_(nombre, encabezados) {
  const libro = SpreadsheetApp.getActiveSpreadsheet();
  let h = libro.getSheetByName(nombre);
  if (!h) h = libro.insertSheet(nombre);
  if (h.getLastRow() === 0) {
    h.getRange(1, 1, 1, encabezados.length).setValues([encabezados]).setFontWeight('bold');
    h.setFrozenRows(1);
  }
  return h;
}

function sincronizar() {
  const candado = LockService.getScriptLock();
  if (!candado.tryLock(1000)) return;
  const inicio = Date.now();
  FIN_DURO_ = inicio + 5.5 * 60 * 1000;
  const sinTiempo = () => Date.now() - inicio > CONFIG.MINUTOS_MAX * 60 * 1000;
  const hoja = hoja_(CONFIG.PESTANA, ENCABEZADOS);
  const bitacora = hoja_(CONFIG.PESTANA_BITACORA, ['Fecha', 'Filas nuevas', 'Siguiente día pendiente', 'Estado',
    'Detalle']);
  const ids = idsRegistrados_(hoja);
  const ctx = {yo: Session.getEffectiveUser().getEmail().toLowerCase(), etiquetas: nombresEtiquetas_()};
  const hoy = inicioDia_(Date.now());
  const repaso = hoy - CONFIG.DIAS_REPASO * DIA_MS;
  let cursor = leerCursor_();
  let nuevas = 0;
  let estado = 'Al día';
  try {
    let dia = cursor.dia;
    let token = cursor.token;
    while (dia <= hoy) {
      const q = 'after:' + Math.floor(dia / 1000) + ' before:' + Math.floor((dia + DIA_MS) / 1000);
      do {
        if (sinTiempo()) {
          cursor = {dia: dia, token: token};
          estado = 'Pendiente (continúa en la próxima ejecución)';
          return;
        }
        const r = gmail_(() => Gmail.Users.Messages.list('me', {q: q, maxResults: CONFIG.POR_PAGINA,
          pageToken: token || undefined, includeSpamTrash: false}));
        const filas = [];
        let cortado = false;
        try {
          for (const m of (r.messages || [])) {
            if (ids.has(m.id)) continue;
            if (sinTiempo()) break;
            const msg = gmail_(() => Gmail.Users.Messages.get('me', m.id, {format: 'metadata',
              metadataHeaders: CABECERAS}));
            filas.push(fila_(msg, ctx));
            ids.add(m.id);
            Utilities.sleep(CONFIG.PAUSA_MS);
          }
        } catch (e) {
          if (!(e instanceof SinCuota)) throw e;
          cortado = true;
        } finally {
          escribir_(hoja, filas);
          nuevas += filas.length;
        }
        if (cortado) {
          cursor = {dia: dia, token: token};
          estado = 'Pendiente (cuota de Gmail: continúa en la próxima ejecución)';
          return;
        }
        if (sinTiempo()) {
          cursor = {dia: dia, token: token};
          estado = 'Pendiente (continúa en la próxima ejecución)';
          return;
        }
        token = r.nextPageToken || null;
      } while (token);
      dia += DIA_MS;
      cursor = {dia: Math.min(dia, repaso), token: null};
    }
  } catch (e) {
    if (e instanceof SinCuota) {
      estado = 'Pendiente (cuota de Gmail: continúa en la próxima ejecución)';
      return;
    }
    estado = 'Error';
    bitacora.appendRow([new Date(), nuevas, fechaTexto_(cursor.dia), estado, String(e && e.stack || e)]);
    guardarCursor_(cursor);
    candado.releaseLock();
    throw e;
  } finally {
    if (estado !== 'Error') {
      guardarCursor_(cursor);
      bitacora.appendRow([new Date(), nuevas, fechaTexto_(cursor.dia), estado, '']);
      candado.releaseLock();
    }
  }
}

function idsRegistrados_(hoja) {
  const n = hoja.getLastRow() - 1;
  if (n <= 0) return new Set();
  return new Set(hoja.getRange(2, 2, n, 1).getValues().map(r => String(r[0])));
}

function escribir_(hoja, filas) {
  if (!filas.length) return;
  hoja.getRange(hoja.getLastRow() + 1, 1, filas.length, ENCABEZADOS.length).setValues(filas);
}

function leerCursor_() {
  const v = PropertiesService.getScriptProperties().getProperty(PROP_CURSOR);
  if (v) return JSON.parse(v);
  return {dia: new Date(CONFIG.FECHA_INICIO + 'T00:00:00-05:00').getTime(), token: null};
}

function guardarCursor_(c) {
  PropertiesService.getScriptProperties().setProperty(PROP_CURSOR, JSON.stringify(c));
}

function nombresEtiquetas_() {
  const out = {};
  (Gmail.Users.Labels.list('me').labels || []).forEach(l => { out[l.id] = l.name; });
  return out;
}

function fila_(msg, ctx) {
  const h = {};
  ((msg.payload && msg.payload.headers) || []).forEach(x => { h[x.name.toLowerCase()] = x.value || ''; });
  const de = (correos_(h['from'])[0] || '');
  const etiquetas = (msg.labelIds || []);
  const tipo = tipo_(de, etiquetas, ctx.yo);
  const rebote = tipo === 'Rebote' ? rebote_(h, msg.snippet || '', ctx.yo) : {destino: '', tipo: '', motivo: ''};
  const todos = [].concat(correos_(h['from']), correos_(h['to']), correos_(h['cc']), correos_(h['bcc']),
    correos_(rebote.destino));
  const externos = Array.from(new Set(todos.filter(c => c !== ctx.yo && !interno_(c) && !automatico_(c))));
  return [
    new Date(Number(msg.internalDate)), msg.id, h['message-id'] || '', msg.threadId, tipo, de, nombre_(h['from']),
    celda_(correos_(h['to']).join(', ')), celda_(correos_(h['cc']).join(', ')), celda_(correos_(h['bcc']).join(', ')),
    celda_(h['subject'] || ''),
    etiquetas.filter(e => e !== 'UNREAD' && e !== 'IMPORTANT' && e.indexOf('CATEGORY_') !== 0)
      .map(e => (ctx.etiquetas && ctx.etiquetas[e]) || e).join(', '),
    h['in-reply-to'] || '', rebote.destino, rebote.tipo, rebote.motivo, celda_(externos.join(', ')), new Date(),
  ];
}

function tipo_(de, etiquetas, yo) {
  if (automatico_(de)) return 'Rebote';
  if (etiquetas.indexOf('SENT') >= 0 || de === yo) return 'Enviado';
  if (/^gestor\./.test(de)) return 'Gestor';
  if (interno_(de)) return 'Interno';
  return 'Recibido';
}

function rebote_(h, snippet, yo) {
  const texto = decodificar_(snippet);
  const destino = correos_(h['x-failed-recipients'])[0] ||
    correos_(texto).filter(c => c !== yo && !automatico_(c))[0] || '';
  const demora = /delay|retras|demor|temporar|will retry|reintent/i.test((h['subject'] || '') + ' ' + texto);
  let motivo = 'Otro';
  if (demora) motivo = 'Demora en la entrega';
  else if (/does ?n.?t exist|no existe|couldn.?t be found|not found|no se (ha )?encontr|unknown user|no such user|user unknown/i.test(texto)) motivo = 'La dirección no existe';
  else if (/full|quota|lleno|cuota|storage/i.test(texto)) motivo = 'Buzón lleno';
  else if (/domain|dominio|dns/i.test(texto)) motivo = 'Dominio inválido';
  else if (/block|bloque|reject|rechaz|policy|pol[ií]tica|spam/i.test(texto)) motivo = 'Rechazado por el servidor';
  return {destino: destino, tipo: demora ? 'Demora' : 'Fallido', motivo: motivo};
}

function correos_(texto) {
  return ((String(texto || '').match(RE_CORREO)) || []).map(c => c.toLowerCase().replace(/^'+|'+$/g, ''));
}

function nombre_(from) {
  const s = String(from || '');
  const i = s.indexOf('<');
  return i > 0 ? s.slice(0, i).replace(/"/g, '').trim() : '';
}

function interno_(correo) {
  const dom = correo.split('@')[1] || '';
  return CONFIG.DOMINIOS_INTERNOS.some(d => dom === d || dom.endsWith('.' + d));
}

function automatico_(correo) {
  return /^(mailer-daemon|postmaster)@/.test(correo);
}

function decodificar_(s) {
  return String(s).replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>')
    .replace(/&amp;/g, '&');
}

function celda_(s) {
  s = String(s || '');
  if (s.length > CONFIG.MAX_CELDA) s = s.slice(0, CONFIG.MAX_CELDA) + ' …';
  return /^[=+\-@]/.test(s) ? "'" + s : s;
}

function inicioDia_(ms) {
  return Math.floor((ms - UTC_BOGOTA_MS) / DIA_MS) * DIA_MS + UTC_BOGOTA_MS;
}

function fechaTexto_(ms) {
  return Utilities.formatDate(new Date(ms), 'America/Bogota', 'yyyy-MM-dd');
}
