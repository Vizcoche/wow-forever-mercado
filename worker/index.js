/**
 * Proxy de la armería de WoW Forever (foreverspec.com) para su uso desde el
 * navegador (la armería no manda Access-Control-Allow-Origin).
 *
 * Ruta única:  /pj?nombre=<nombre-apellido>&locale=es
 *   - Permite solo el host foreverspec.com.
 *   - Caché de 60 s con la Cache API (guardamos el cuerpo SIN cabecera CORS para
 *     no cachear el origen; el CORS se añade en el momento de servir).
 *   - CORS abierto SOLO para https://vizcoche.github.io (preflight incluido).
 *   - Siempre pide &refresh=1 (foreverspec cachea 10 min y sirve el equipo viejo).
 * Lo que no sea /pj o no se ajuste al patrón → 404/400.
 */

const UPSTREAM = "https://foreverspec.com";
const ORIGEN = "https://vizcoche.github.io";
const CACHE_SEG = 60;

function cors(origen) {
  const cab = {
    "Cache-Control": `public, max-age=${CACHE_SEG}`,
    "Vary": "Origin",
  };
  if (origen === ORIGEN) cab["Access-Control-Allow-Origin"] = ORIGEN;
  return cab;
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const origen = request.headers.get("Origin") || "";

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: {
        ...cors(origen), "Access-Control-Allow-Methods": "GET, OPTIONS", "Access-Control-Allow-Headers": "*",
      }});
    }

    if (url.pathname !== "/pj") return new Response("no encontrado", { status: 404 });

    const nombre = (url.searchParams.get("nombre") || "").trim();
    const locale = url.searchParams.get("locale") || "es";
    if (!nombre) return new Response(JSON.stringify({ error: "falta nombre=?slug" }),
                                     { status: 400, headers: { "content-type": "application/json" } });
    if (!/^[a-z0-9á-ÿ\-]+$/i.test(nombre)) return new Response(JSON.stringify({ error: "nombre no válido" }),
                                     { status: 400, headers: { "content-type": "application/json" } });

    const cacheKey = new Request(url.toString());
    const cache = caches.default;

    let cuerpo = "", estado = 500, ctype = "application/json; charset=utf-8";

    const hit = await cache.match(cacheKey);
    if (hit) {
      cuerpo = await hit.text();
      estado = hit.status;
      ctype = hit.headers.get("content-type") || ctype;
    } else {
      const destino = new URL(`/api/armory/eu/${encodeURIComponent(nombre)}`, UPSTREAM);
      destino.searchParams.set("locale", locale);
      destino.searchParams.set("refresh", "1");
      try {
        const arriba = await fetch(destino, { headers: { "User-Agent": "WoWForeverMercado/0.1 (Cloudflare Worker)" } });
        cuerpo = await arriba.text();
        estado = arriba.status;
        ctype = arriba.headers.get("content-type") || ctype;
        if (estado >= 200 && estado < 400) {
          const guardado = new Response(cuerpo, { status: estado, headers: { "content-type": ctype } });
          ctx.waitUntil(cache.put(cacheKey, guardado));
        }
      } catch (e) {
        cuerpo = JSON.stringify({ error: "no se pudo contactar con la armería" });
        estado = 502;
      }
    }

    return new Response(cuerpo, { status: estado, headers: { ...cors(origen), "content-type": ctype } });
  },
};