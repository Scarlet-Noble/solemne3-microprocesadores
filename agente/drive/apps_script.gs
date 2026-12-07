/**
 * Apps Script del agente: escribe y lee SOLO en la carpeta Agente_eqXX/ de Drive.
 * Rol: Datos y agente.
 *
 * Instalación (una vez, con la cuenta dueña de la carpeta):
 *  1. Drive → crear la carpeta Agente_eqXX/ con agente.md y politicas.json
 *     (copias en agente/drive/agente.md y agente/politicas.json).
 *  2. script.google.com → Nuevo proyecto → pegar este archivo.
 *  3. Configuración del proyecto → Propiedades del script:
 *       CLAVE       = una clave larga y aleatoria (la misma que DRIVE_ENDPOINT_KEY)
 *       CARPETA_ID  = el id de Agente_eqXX/ (lo que va después de /folders/ en la URL)
 *  4. Implementar → Nueva implementación → Aplicación web:
 *       Ejecutar como: Yo · Quién tiene acceso: Cualquier usuario
 *     La URL /exec resultante va en DRIVE_ENDPOINT_URL (GitHub Secrets y .env).
 *  "Cualquier usuario" es seguro porque toda llamada sin la CLAVE correcta se
 *  rechaza, y el script solo toca los archivos de la lista blanca de abajo.
 *
 * API:
 *  GET  ?clave=...&archivo=decision.json        → {ok, contenido}
 *  POST {"clave", "accion": "reemplazar"|"agregar", "archivo", "contenido", "id"}
 *       "agregar" (memoria.jsonl) no duplica una línea con el mismo "id".
 */

var PERMITIDOS = /^(agente\.md|politicas\.json|memoria\.jsonl|decision\.json|informes\/[A-Za-z0-9_.-]{1,80}\.md)$/;

function responder_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

function autorizado_(clave) {
  var esperada = PropertiesService.getScriptProperties().getProperty('CLAVE');
  return !!esperada && esperada.length >= 16 && clave === esperada;
}

function carpeta_(ruta, crear) {
  var raiz = DriveApp.getFolderById(PropertiesService.getScriptProperties().getProperty('CARPETA_ID'));
  var partes = ruta.split('/');
  var nombre = partes.pop();
  var dir = raiz;
  for (var i = 0; i < partes.length; i++) {
    var it = dir.getFoldersByName(partes[i]);
    if (it.hasNext()) dir = it.next();
    else if (crear) dir = dir.createFolder(partes[i]);
    else return null;
  }
  return { dir: dir, nombre: nombre };
}

function archivo_(ruta) {
  var c = carpeta_(ruta, false);
  if (!c) return null;
  var it = c.dir.getFilesByName(c.nombre);
  return it.hasNext() ? it.next() : null;
}

function doGet(e) {
  var p = (e && e.parameter) || {};
  if (!autorizado_(p.clave)) return responder_({ ok: false, error: 'clave inválida' });
  if (!PERMITIDOS.test(p.archivo || '')) return responder_({ ok: false, error: 'archivo no permitido' });
  var f = archivo_(p.archivo);
  if (!f) return responder_({ ok: false, error: 'no existe' });
  return responder_({ ok: true, contenido: f.getBlob().getDataAsString('UTF-8') });
}

function doPost(e) {
  var cuerpo;
  try {
    cuerpo = JSON.parse(e.postData.contents);
  } catch (err) {
    return responder_({ ok: false, error: 'JSON inválido' });
  }
  if (!autorizado_(cuerpo.clave)) return responder_({ ok: false, error: 'clave inválida' });
  var ruta = cuerpo.archivo || '';
  if (!PERMITIDOS.test(ruta)) return responder_({ ok: false, error: 'archivo no permitido' });
  if (ruta === 'agente.md' || ruta === 'politicas.json') {
    return responder_({ ok: false, error: 'el agente no puede cambiar su definición ni sus políticas' });
  }
  var contenido = String(cuerpo.contenido || '');
  if (contenido.length > 200000) return responder_({ ok: false, error: 'contenido demasiado grande' });

  var lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try {
    var f = archivo_(ruta);
    if (cuerpo.accion === 'agregar') {
      var previo = f ? f.getBlob().getDataAsString('UTF-8') : '';
      if (cuerpo.id && previo.indexOf('"id": "' + cuerpo.id + '"') >= 0) {
        return responder_({ ok: true, duplicado: true });
      }
      contenido = previo + contenido;
    }
    if (f) {
      f.setContent(contenido);
    } else {
      var c = carpeta_(ruta, true);
      c.dir.createFile(c.nombre, contenido, ruta.slice(-3) === '.md' ? 'text/markdown' : 'application/json');
    }
    return responder_({ ok: true });
  } finally {
    lock.releaseLock();
  }
}
