import type { Plugin } from 'vite';
import { LEGACY_PALETTE_MAP } from '../src/theme/legacy-palette-map';

// Matches #RRGGBB and #RRGGBBAA; the lookahead stops us eating the head of a longer hex run.
// The lookbehind skips escaped selectors (.bg-\[\#FFF5F9\]): they must keep matching the class names in the TSX.
const HEX_RE = /(?<!\\)#([0-9a-fA-F]{8}|[0-9a-fA-F]{6})(?![0-9a-fA-F])/g;
const CSS_ID_RE = /\.(css|scss|sass|less|styl|stylus|pcss|postcss)(?:$|\?)/;

function remap(source: string): string {
  return source.replace(HEX_RE, (match, digits: string) => {
    const base = `#${digits.slice(0, 6).toUpperCase()}`;
    const next = LEGACY_PALETTE_MAP[base];
    if (!next) return match;
    // Keep the alpha byte of #RRGGBBAA untouched.
    return digits.length === 8 ? next + digits.slice(6) : next;
  });
}

/**
 * Re-colours the hex values that v1 components hardcode via Tailwind arbitrary
 * classes (bg-[#FFF5F9]...) without editing the v1 sources. Only CSS is touched:
 * dev serves CSS wrapped in JS modules (transform), build emits .css assets
 * (generateBundle), so both paths are covered.
 */
export function legacyPaletteRemap(): Plugin {
  return {
    name: 'legacy-palette-remap',
    enforce: 'post',
    transform(code, id) {
      if (!CSS_ID_RE.test(id)) return null;
      const out = remap(code);
      return out === code ? null : { code: out, map: null };
    },
    generateBundle(_options, bundle) {
      for (const file of Object.values(bundle)) {
        if (file.type === 'asset' && file.fileName.endsWith('.css')) {
          const text = typeof file.source === 'string' ? file.source : Buffer.from(file.source).toString('utf8');
          file.source = remap(text);
        }
      }
    },
  };
}
