// Único lugar donde aparece la URL de la API.
// El front NUNCA habla con MySQL: solo con la API, por HTTP + JSON.
// "||" (y no "??") para que un VITE_API_URL vacío en el .env use el valor por defecto.
export const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api";
