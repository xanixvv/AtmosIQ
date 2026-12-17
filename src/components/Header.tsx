
"use client";

import { useEffect, useRef, useState } from "react";
import {
  ChevronDown,
  Moon,
  Sun,
  Menu,
  X,
} from "lucide-react";
import { useSharedTheme } from "@/components/ThemeProvider";

type MenuName = "Monitor" | "Explore";

const navigation = {
  Monitor: [
    {
      title: "Live Air Quality",
      description: "Station readings and conditions",
      label: "Live air",
    },
    {
      title: "India Air Map",
      description: "Explore monitoring locations",
      label: "Overview",
    },
    {
      title: "Station Network",
      description: "View the monitoring network",
      label: "Station Network",
    },
  ],
  Explore: [
    {
      title: "48-Hour Forecast",
      description: "Forecast models and availability",
      label: "Forecast",
    },
    {
      title: "FireWatch",
      description: "Satellite thermal anomalies",
      label: "FireWatch",
    },
    {
      title: "Source Intelligence",
      description: "Explore environmental signals",
      label: "Intelligence",
    },
    {
      title: "Human Impact",
      description: "Understand health and everyday implications",
      label: "Human Impact",
    },
  ],
};

export default function Header({
  active,
  onNavigate,
}: {
  active: string;
  onNavigate: (label: string) => void;
}) {
  const [activeMenu, setActiveMenu] = useState<MenuName | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const headerRef = useRef<HTMLElement>(null);
  const { theme, toggleTheme } = useSharedTheme();

  useEffect(() => {
    function handleOutsideClick(event: MouseEvent) {
      if (
        headerRef.current &&
        !headerRef.current.contains(event.target as Node)
      ) {
        setActiveMenu(null);
        setMobileOpen(false);
      }
    }

    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setActiveMenu(null);
        setMobileOpen(false);
      }
    }

    document.addEventListener("mousedown", handleOutsideClick);
    document.addEventListener("keydown", handleEscape);

    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
      document.removeEventListener("keydown", handleEscape);
    };
  }, []);

  function navigate(label: string) {
    onNavigate(label);
    setActiveMenu(null);
    setMobileOpen(false);
  }

  function toggleMenu(menu: MenuName) {
    setActiveMenu((current) => current === menu ? null : menu);
  }

  return (
    <header className="atmos-header" ref={headerRef}>
      <div className="header-inner">
        <button
          className="atmos-logo"
          onClick={() => navigate("Overview")}
          type="button"
          aria-label="AtmosIQ home"
        >
          <span className="logo-mark">A</span>
          <span>
            Atmos<span className="logo-accent">IQ</span>
          </span>
        </button>

        <nav
          className={`header-navigation ${mobileOpen ? "nav-open" : ""}`}
          aria-label="Main navigation"
        >
          {(Object.keys(navigation) as MenuName[]).map((menu) => {
            const isOpen = activeMenu === menu;

            return (
              <div
                key={menu}
                className={`nav-dropdown ${isOpen ? "is-open" : ""}`}
                onMouseEnter={() => {
                  if (!mobileOpen) setActiveMenu(menu);
                }}
                onMouseLeave={() => {
                  if (!mobileOpen) setActiveMenu(null);
                }}
              >
                <button
                  type="button"
                  className={`nav-trigger ${
                    (menu === "Monitor" &&
                      ["Overview", "Live air", "Station Network"].includes(active)) ||
                    (menu === "Explore" &&
                      ["Forecast", "FireWatch", "Intelligence", "Human Impact"].includes(active))
                      ? "selected"
                      : ""
                  }`}
                  aria-expanded={isOpen}
                  aria-haspopup="true"
                  onClick={() => {
                    if (mobileOpen) toggleMenu(menu);
                  }}
                  onFocus={() => setActiveMenu(menu)}
                >
                  {menu}
                  <ChevronDown
                    size={14}
                    className={`nav-chevron ${isOpen ? "rotated" : ""}`}
                  />
                </button>

                <div className="dropdown-panel">
                  {navigation[menu].map((item) => (
                    <button
                      type="button"
                      className="dropdown-item"
                      key={item.title}
                      onClick={() => navigate(item.label)}
                    >
                      <span className="dropdown-item-copy">
                        <span className="dropdown-title">
                          {item.title}
                        </span>
                        <span className="dropdown-description">
                          {item.description}
                        </span>
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            );
          })}

          <button
            type="button"
            className={`nav-link ${active === "About" ? "selected" : ""}`}
            onClick={() => navigate("About")}
          >
          Research
          </button>
        </nav>

        <div className="header-actions">
          <button
            type="button"
            className="theme-toggle"
            onClick={toggleTheme}
            aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
          >
            {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            <span>{theme === "dark" ? "LIGHT" : "DARK"}</span>
          </button>

          <button
            type="button"
            className="mobile-toggle"
            onClick={() => {
              setMobileOpen((current) => !current);
              setActiveMenu(null);
            }}
            aria-label="Toggle navigation"
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <X size={19} /> : <Menu size={19} />}
          </button>
        </div>
      </div>
    </header>
  );
}
