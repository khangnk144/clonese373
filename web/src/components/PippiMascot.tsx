import React from 'react';

interface PippiMascotProps {
  className?: string;
  size?: number;
  mood?: 'waving' | 'speaking' | 'celebrating' | 'thinking';
}

export const PippiMascot: React.FC<PippiMascotProps> = ({
  className = '',
  size = 120,
  mood = 'waving',
}) => {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 200 200"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={`select-none filter drop-shadow-sm ${className}`}
    >
      <defs>
        {/* Gradients */}
        <linearGradient id="pippi-body" x1="100" y1="40" x2="100" y2="170" gradientUnits="userSpaceOnUse">
          <stop stopColor="#FFF9FB" />
          <stop stopColor="#FFEBF3" />
        </linearGradient>
        <linearGradient id="pippi-ear" x1="0" y1="0" x2="0" y2="1">
          <stop stopColor="#FFCCD9" />
          <stop stopColor="#FFA6C0" />
        </linearGradient>
        <linearGradient id="pippi-bow" x1="0" y1="0" x2="1" y2="1">
          <stop stopColor="#FF6FA5" />
          <stop stopColor="#E04A86" />
        </linearGradient>
        <linearGradient id="pippi-cheek" x1="0" y1="0" x2="1" y2="1">
          <stop stopColor="#FFAEC7" stopOpacity="0.75" />
          <stop stopColor="#FF85A8" stopOpacity="0.3" />
        </linearGradient>
        <linearGradient id="pippi-badge" x1="0" y1="0" x2="0" y2="1">
          <stop stopColor="#FFE599" />
          <stop stopColor="#FFC46B" />
        </linearGradient>
      </defs>

      {/* Decorative sparkles for celebrating */}
      {mood === 'celebrating' && (
        <g className="animate-pulse">
          <path d="M30 40L33 30L36 40L46 43L36 46L33 56L30 46L20 43Z" fill="#FFC46B" />
          <path d="M165 35L167 27L169 35L177 37L169 39L167 47L165 39L157 37Z" fill="#FF6FA5" />
          <path d="M175 140L177 134L179 140L185 142L179 144L177 150L175 144L169 142Z" fill="#FFC46B" />
          <circle cx="25" cy="130" r="3" fill="#FF6FA5" />
          <circle cx="170" cy="80" r="4" fill="#FFAEC7" />
        </g>
      )}

      {/* Ears (cute soft cat / bunny style) */}
      {/* Left Ear */}
      <path
        d="M58 75 C45 35, 52 20, 72 40 C76 44, 78 55, 78 68 Z"
        fill="#FFEBF3"
        stroke="#FFCCE1"
        strokeWidth="3.5"
        strokeLinejoin="round"
      />
      <path d="M62 65 C55 42, 60 32, 70 45 Z" fill="url(#pippi-ear)" opacity="0.8" />

      {/* Right Ear */}
      <path
        d="M142 75 C155 35, 148 20, 128 40 C124 44, 122 55, 122 68 Z"
        fill="#FFEBF3"
        stroke="#FFCCE1"
        strokeWidth="3.5"
        strokeLinejoin="round"
      />
      <path d="M138 65 C145 42, 140 32, 130 45 Z" fill="url(#pippi-ear)" opacity="0.8" />

      {/* Head / Body Base */}
      <ellipse
        cx="100"
        cy="105"
        rx="54"
        ry="48"
        fill="url(#pippi-body)"
        stroke="#FFCCE1"
        strokeWidth="4"
      />

      {/* Ribbon Bow on left ear 🎀 */}
      <g transform="translate(62, 45)">
        {/* Left wing */}
        <path
          d="M0 8 C-14 -2, -18 14, 0 10 Z"
          fill="url(#pippi-bow)"
          stroke="#C2366F"
          strokeWidth="1.5"
        />
        {/* Right wing */}
        <path
          d="M0 8 C14 -2, 18 14, 0 10 Z"
          fill="url(#pippi-bow)"
          stroke="#C2366F"
          strokeWidth="1.5"
        />
        {/* Center knot */}
        <circle cx="0" cy="9" r="4.5" fill="#FFE0EC" stroke="#C2366F" strokeWidth="1.5" />
        {/* Ribbon tails */}
        <path d="M-2 12 Q-6 20 -10 22 Q-3 16 -1 13 Z" fill="#E04A86" />
        <path d="M2 12 Q6 20 10 22 Q3 16 1 13 Z" fill="#E04A86" />
      </g>

      {/* Headset for 'speaking' mood */}
      {mood === 'speaking' && (
        <g>
          {/* Headband */}
          <path
            d="M52 100 C50 55, 150 55, 148 100"
            fill="none"
            stroke="#5B2B3F"
            strokeWidth="3.5"
            strokeLinecap="round"
          />
          {/* Earcups */}
          <rect x="42" y="90" width="10" height="20" rx="4" fill="#FF6FA5" stroke="#5B2B3F" strokeWidth="2" />
          <rect x="148" y="90" width="10" height="20" rx="4" fill="#FF6FA5" stroke="#5B2B3F" strokeWidth="2" />
          {/* Mic boom */}
          <path d="M47 105 Q55 135 78 128" fill="none" stroke="#5B2B3F" strokeWidth="2.5" strokeLinecap="round" />
          <circle cx="80" cy="127" r="4" fill="#FFC46B" stroke="#5B2B3F" strokeWidth="1.5" />
        </g>
      )}

      {/* Cute Blush Cheeks */}
      <ellipse cx="68" cy="116" rx="9" ry="6" fill="url(#pippi-cheek)" />
      <ellipse cx="132" cy="116" rx="9" ry="6" fill="url(#pippi-cheek)" />

      {/* Eyes */}
      {mood === 'celebrating' ? (
        // Happy closed crescent eyes ^ ^
        <g stroke="#5B2B3F" strokeWidth="3.5" strokeLinecap="round">
          <path d="M72 104 Q80 96 88 104" fill="none" />
          <path d="M112 104 Q120 96 128 104" fill="none" />
        </g>
      ) : mood === 'thinking' ? (
        // Thinking eyes looking up
        <g>
          <ellipse cx="80" cy="100" rx="5" ry="6.5" fill="#5B2B3F" />
          <ellipse cx="120" cy="100" rx="5" ry="6.5" fill="#5B2B3F" />
          <circle cx="82" cy="98" r="2" fill="#FFFFFF" />
          <circle cx="122" cy="98" r="2" fill="#FFFFFF" />
        </g>
      ) : (
        // Big sparkling friendly eyes
        <g>
          <ellipse cx="80" cy="103" rx="5.5" ry="7" fill="#5B2B3F" />
          <ellipse cx="120" cy="103" rx="5.5" ry="7" fill="#5B2B3F" />
          {/* Eye sparkles */}
          <circle cx="78.5" cy="100.5" r="2.2" fill="#FFFFFF" />
          <circle cx="82" cy="105" r="1.2" fill="#FFFFFF" />
          <circle cx="118.5" cy="100.5" r="2.2" fill="#FFFFFF" />
          <circle cx="122" cy="105" r="1.2" fill="#FFFFFF" />
        </g>
      )}

      {/* Tiny Nose */}
      <polygon points="98,111 102,111 100,113.5" fill="#FF85A8" />

      {/* Smiling Mouth */}
      {mood === 'celebrating' ? (
        <path
          d="M93 115 Q100 126 107 115"
          fill="#FF6FA5"
          stroke="#5B2B3F"
          strokeWidth="2.5"
          strokeLinecap="round"
        />
      ) : (
        <path
          d="M94 115 Q97 120 100 117 Q103 120 106 115"
          fill="none"
          stroke="#5B2B3F"
          strokeWidth="2.2"
          strokeLinecap="round"
        />
      )}

      {/* Hands / Stationery details */}
      {mood === 'waving' && (
        <g>
          {/* Left waving paw */}
          <g className="animate-bounce" style={{ animationDuration: '2s' }}>
            <ellipse
              cx="44"
              cy="95"
              rx="9"
              ry="11"
              transform="rotate(-25 44 95)"
              fill="#FFF0F5"
              stroke="#FFCCE1"
              strokeWidth="3"
            />
          </g>
          {/* Right stationary clipboard */}
          <rect x="136" y="112" width="22" height="30" rx="3" fill="#FFEBF3" stroke="#FFCCE1" strokeWidth="2" />
          <rect x="142" y="109" width="10" height="5" rx="1.5" fill="#FFC46B" />
          <line x1="140" y1="120" x2="154" y2="120" stroke="#FF85A8" strokeWidth="1.5" strokeLinecap="round" />
          <line x1="140" y1="126" x2="152" y2="126" stroke="#FF85A8" strokeWidth="1.5" strokeLinecap="round" />
          <line x1="140" y1="132" x2="148" y2="132" stroke="#FF85A8" strokeWidth="1.5" strokeLinecap="round" />
        </g>
      )}

      {mood === 'thinking' && (
        <g>
          {/* Pencil held to chin */}
          <path
            d="M60 128 L82 118 L86 126 L64 136 Z"
            fill="#FFC46B"
            stroke="#5B2B3F"
            strokeWidth="1.5"
          />
          <polygon points="82,118 88,115 86,126" fill="#FFEBF3" stroke="#5B2B3F" strokeWidth="1" />
          <polygon points="86,116 88,115 87,119" fill="#5B2B3F" />
        </g>
      )}

      {/* Cute Examiner ID Badge pinned */}
      <g transform="translate(90, 142)">
        <rect
          x="-15"
          y="0"
          width="30"
          height="16"
          rx="3"
          fill="url(#pippi-badge)"
          stroke="#E69500"
          strokeWidth="1"
        />
        <text
          x="0"
          y="11"
          textAnchor="middle"
          fill="#5B2B3F"
          fontSize="7.5"
          fontWeight="bold"
          fontFamily="system-ui, sans-serif"
        >
          PIPPI
        </text>
      </g>
    </svg>
  );
};
