
"use client";

import { useEffect, useRef, useState } from "react";
import {
  Activity, ArrowUpRight, ChevronDown, Flame, Gauge,
  Layers3, Map, Moon, Radio, Satellite, Sun, Wind, Menu, X
} from "lucide-react";
import { useSharedTheme } from "@/components/ThemeProvider";

type MenuName = "Monitor" | "Explore";

const navigation = {
  Monitor: [
    { title: "Live Air Quality", description: "Explore current AQI conditions", label: "Live air", icon: Wind },
    { title: "India Air Map", description: "Air quality across regions", label: "Overview", icon: Map },
    { title: "Station Network", description: "Explore monitoring stations", label: "Overview", icon: Radio },
  ],
  Explore: [
    { title: "48-Hour Forecast", description: "See what's coming", label: "Forecast", icon: Activity },
    { title: "FireWatch", description: "Satellite-based fire observations", label: "FireWatch", icon: Flame },
    { title: "Source Intelligence", description: "Signals worth watching", label: "Intelligence", icon: Layers3 },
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
    setActiveMenu(current => current === menu ? null : menu);
  }

  return (
    <header className="atmos-header" ref={headerRef}>
      <div className="header-inner">

        <button
          className="atmos-logo"
          onClick={() => navigate("Overview")}
          type="button"
        >
          <span className="logo-mark">A</span>
          <span>
            Atmos<span className="logo-accent">IQ</span>
            <small>ENVIRONMENTAL INTELLIGENCE</small>
          </span>
        </button>

        <nav
          className={`header-navigation ${mobileOpen ? "nav-open" : ""}`}
          aria-label="Main navigation"
        >
          {(Object.keys(navigation) as MenuName[]).map(menu => {
            const isOpen = activeMenu === menu;
            const Icon = menu === "Monitor" ? Gauge : Satellite;

            return (
              <div
                key={menu}
                className={`nav-dropdown ${isOpen ? "is-open" : ""}`}
              >
                <button
                  type="button"
                  className={`nav-trigger ${
                    (menu === "Monitor" &&
                      ["Overview", "Live air"].includes(active)) ||
                    (menu === "Explore" &&
                      ["Forecast", "FireWatch", "Intelligence"].includes(active))
                      ? "selected"
                      : ""
                  }`}
                  aria-expanded={isOpen}
                  aria-haspopup="true"
                  onClick={() => toggleMenu(menu)}
                >
                  <Icon size={15} />
                  {menu}
                  <ChevronDown
                    size={14}
                    className={`nav-chevron ${isOpen ? "rotated" : ""}`}
                  />
                </button>

                <div className="dropdown-panel">
                  <div className="dropdown-eyebrow">
                    ATMOSIQ / {menu.toUpperCase()}
                  </div>

                  {navigation[menu].map(item => {
                    const ItemIcon = item.icon;

                    return (
                      <button
                        type="button"
                        className="dropdown-item"
                        key={item.title}
                        onClick={() => navigate(item.label)}
                      >
                        <span className="dropdown-item-icon">
                          <ItemIcon size={17} />
                        </span>

                        <span className="dropdown-item-copy">
                          <span className="dropdown-title">
                            {item.title}
                          </span>
                          <span className="dropdown-description">
                            {item.description}
                          </span>
                        </span>

                        <ArrowUpRight size={15} />
                      </button>
                    );
                  })}

                  <div className="dropdown-footer">
                    UNDERSTAND THE AIR. TRACE THE SOURCE.
                  </div>
                </div>
              </div>
            );
          })}

          <button
            type="button"
            className="nav-link"
            onClick={() => navigate("About")}
          >
            About
          </button>
        </nav>

        <div className="header-actions">
          <span className="header-meta">
            <span className="live-indicator" />
            ATMOSPHERE / INTELLIGENCE
          </span>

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
              setMobileOpen(current => !current);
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
