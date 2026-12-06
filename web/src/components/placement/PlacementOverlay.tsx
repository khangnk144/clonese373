import React, { useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';

interface Props {
  className?: string;
  children: React.ReactNode;
}

/** Full-viewport focus-mode layer rendered in document.body, so it sits above app chrome in both web and web-v2. */
export const PlacementOverlay: React.FC<Props> = ({ className = '', children }) => {
  const layerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    // Make the app behind the layer unreachable (Tab, Shift+Tab, screen readers) so nobody leaves mid-exam by
    // accident. Other UC-01 layers (dialogs) stay live; elements someone else already made inert are left alone.
    const behind = Array.from(document.body.children).filter(
      (el): el is HTMLElement =>
        el instanceof HTMLElement &&
        el !== layerRef.current &&
        el.tagName !== 'SCRIPT' &&
        !el.classList.contains('uc01') &&
        !el.hasAttribute('inert')
    );
    const prevAriaHidden = behind.map((el) => el.getAttribute('aria-hidden'));
    behind.forEach((el) => {
      el.setAttribute('inert', '');
      el.setAttribute('aria-hidden', 'true'); // for browsers without inert support
    });

    return () => {
      document.body.style.overflow = prev;
      behind.forEach((el, i) => {
        el.removeAttribute('inert');
        const aria = prevAriaHidden[i];
        if (aria === null) el.removeAttribute('aria-hidden');
        else el.setAttribute('aria-hidden', aria);
      });
    };
  }, []);

  return createPortal(
    <div ref={layerRef} className={`uc01 uc01-overlay ${className}`}>
      {children}
    </div>,
    document.body
  );
};
