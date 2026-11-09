export default function ({ parentElement, data, setTriggerValue }) {
  parentElement.replaceChildren();
  const container = document.createElement("div");
  container.style.cssText = "display:flex;flex-wrap:wrap;gap:0.6rem;align-items:center;margin:0.5rem 0";
  parentElement.appendChild(container);

  function button(label, handler) {
    const element = document.createElement("button");
    element.textContent = label;
    element.style.cssText = "padding:0.45rem 0.8rem;border:1px solid #999;border-radius:0.5rem;background:transparent;color:inherit;cursor:pointer";
    element.onclick = async () => {
      element.disabled = true;
      try {
        await handler();
      } catch (error) {
        if (error.name !== "AbortError") {
          setTriggerValue("event", { kind: "error", message: `${error.name}: ${error.message}` });
        }
      } finally {
        element.disabled = false;
      }
    };
    container.appendChild(element);
  }

  async function snapshot(root) {
    const centers = [];
    for await (const center of root.values()) {
      if (center.kind !== "directory") continue;
      const areas = [];
      for await (const area of center.values()) {
        if (area.kind !== "directory") continue;
        const files = [];
        for await (const file of area.values()) {
          if (file.kind === "file" && /\.(xlsx|json)$/i.test(file.name) && !file.name.startsWith("~$")) {
            files.push(file.name);
          }
        }
        areas.push({ name: area.name, files: files.sort() });
      }
      areas.sort((a, b) => a.name.localeCompare(b.name));
      centers.push({ name: center.name, areas });
    }
    centers.sort((a, b) => a.name.localeCompare(b.name));
    return { id: window.__warehouseFolderId, name: root.name, centers };
  }

  async function folderFor(pending, requestPermission = true) {
    const root = window.__warehouseFolderHandle;
    if (!root || window.__warehouseFolderId !== pending.folder_id) {
      throw new Error("La carpeta no coincide con la seleccionada.");
    }
    if (await root.queryPermission({ mode: "readwrite" }) !== "granted") {
      if (!requestPermission) return null;
      if (await root.requestPermission({ mode: "readwrite" }) !== "granted") {
        throw new Error("No se ha concedido permiso de lectura y escritura.");
      }
    }
    return root;
  }

  function decode(content) {
    const binary = atob(content);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
    return bytes;
  }

  async function encode(file) {
    const bytes = new Uint8Array(await file.arrayBuffer());
    let binary = "";
    for (let i = 0; i < bytes.length; i += 32768) {
      binary += String.fromCharCode(...bytes.subarray(i, i + 32768));
    }
    return btoa(binary);
  }

  async function reportCompletion(kind, root, message) {
    let folder = null;
    let warning = null;
    try {
      folder = await snapshot(root);
    } catch (error) {
      warning = `La operación se completó, pero no se pudo actualizar la carpeta: ${error.message}. Pulsa «Actualizar carpeta».`;
    }
    setTriggerValue("event", { kind, folder, message, warning });
  }

  button("SELECCIONAR CARPETA", async () => {
    if (!window.showDirectoryPicker) {
      throw new Error("No se puede acceder a carpetas en este navegador.");
    }
    const root = await window.showDirectoryPicker({ mode: "readwrite" });
    window.__warehouseFolderHandle = root;
    window.__warehouseFolderId = crypto.randomUUID();
    setTriggerValue("event", { kind: "selected", folder: await snapshot(root) });
  });

  if (data?.folder_id) {
    button("ACTUALIZAR CARPETA", async () => {
      const root = await folderFor({ folder_id: data.folder_id });
      setTriggerValue("event", { kind: "selected", folder: await snapshot(root) });
    });
  }

  const pending = data?.pending;
  if (!pending) {
    if (window.__warehouseActionAttempts) {
      for (const [id, state] of window.__warehouseActionAttempts) {
        if (state === "completed") window.__warehouseActionAttempts.delete(id);
      }
    }
    return;
  }

  async function performAction(root) {
    const center = await root.getDirectoryHandle(pending.center, { create: pending.action === "save" });
    const area = await center.getDirectoryHandle(pending.area, { create: pending.action === "save" });

    if (pending.action === "load") {
      const handle = await area.getFileHandle(pending.file);
      const content = await encode(await handle.getFile());
      let parameters = null;
      try {
        const json = await area.getFileHandle(pending.file.replace(/\.xlsx$/i, ".json"));
        parameters = await encode(await json.getFile());
      } catch (error) {
        if (error.name !== "NotFoundError") throw error;
      }
      setTriggerValue("event", {
        kind: "loaded", action_id: pending.id, folder_id: pending.folder_id, center: pending.center,
        area: pending.area, file: pending.file, content, parameters,
      });
    } else if (pending.action === "save") {
      for (const file of pending.files) {
        try {
          await area.getFileHandle(file.name);
          throw new Error(`El archivo ${file.name} ya existe.`);
        } catch (error) {
          if (error.name !== "NotFoundError") throw error;
        }
      }
      const written = [];
      try {
        for (const file of pending.files) {
          const handle = await area.getFileHandle(file.name, { create: true });
          const writable = await handle.createWritable();
          await writable.write(decode(file.content));
          await writable.close();
          written.push(file.name);
        }
      } catch (error) {
        throw new Error(`No se pudo completar el guardado. Archivos terminados: ${written.join(", ") || "ninguno"}. Puede haber un archivo incompleto; revisa y actualiza la carpeta. ${error.message}`);
      }
      await reportCompletion("saved", root, `Se guardó la estructura correctamente. ${pending.files.map(file => file.name).join(", ")}`);
    } else if (pending.action === "delete") {
      await area.removeEntry(pending.file);
      try {
        await area.removeEntry(pending.file.replace(/\.xlsx$/i, ".json"));
      } catch (error) {
        if (error.name !== "NotFoundError") {
          throw new Error(`El Excel se eliminó, pero no se pudo eliminar su JSON. Cancela la operación y actualiza la carpeta: ${error.message}`);
        }
      }
      await reportCompletion("deleted", root, `Estructura ${pending.file} eliminada.`);
    }
  }

  if (pending.action === "save" || pending.action === "load" || pending.action === "delete") {
    const attempts = window.__warehouseActionAttempts || (window.__warehouseActionAttempts = new Map());
    const state = attempts.get(pending.id);
    const loading = pending.action === "load";
    const deleting = pending.action === "delete";
    const permissionLabel = loading ? "Conceder permiso y cargar" :
      deleting ? "Conceder permiso y eliminar" : "Conceder permiso y guardar";
    const retryLabel = loading ? "Reintentar carga" :
      deleting ? "Reintentar eliminación" : "Reintentar guardado";

    async function execute(requestPermission) {
      attempts.set(pending.id, "running");
      try {
        const root = await folderFor(pending, requestPermission);
        if (!root) {
          attempts.set(pending.id, "permission");
          renderRetry(permissionLabel);
          return;
        }
        await performAction(root);
        attempts.set(pending.id, "completed");
      } catch (error) {
        attempts.set(pending.id, "failed");
        setTriggerValue("event", { kind: "error", action_id: pending.id, message: `${error.name}: ${error.message}` });
        renderRetry(retryLabel);
      }
    }

    function renderRetry(label) {
      if (!loading) {
        button("Cancelar operación", async () => {
          attempts.delete(pending.id);
          setTriggerValue("event", { kind: "cancelled" });
        });
      }
      button(label, () => execute(true));
    }

    if (!state) {
      execute(false);
    } else if (state === "permission") {
      renderRetry(permissionLabel);
    } else if (state === "failed") {
      renderRetry(retryLabel);
    }
    return;
  }

  setTriggerValue("event", { kind: "error", action_id: pending.id, message: "Operación de carpeta desconocida." });
}
