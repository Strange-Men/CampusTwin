import { useEffect, useState } from "react";
import { loadCampusLayout, type CampusLayout } from "./layout";

/**
 * Loads the static replica layout once per page. A failure is non-blocking: the six
 * business buildings keep rendering from the API, only the decorative base is missing.
 */
export function useCampusLayout(): CampusLayout | null {
  const [layout, setLayout] = useState<CampusLayout | null>(null);
  useEffect(() => {
    let active = true;
    loadCampusLayout()
      .then((value) => {
        if (active) setLayout(value);
      })
      .catch(() => {
        if (active) setLayout(null);
      });
    return () => {
      active = false;
    };
  }, []);
  return layout;
}
