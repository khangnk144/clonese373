import React from 'react';

interface PippiMascotProps {
  className?: string;
  size?: number;
  mood?: 'waving' | 'speaking' | 'celebrating' | 'thinking';
}

const wavingMascotImage = new URL('../assets/pippi-mascot.png', import.meta.url).href;
const laptopMascotImage = new URL('../assets/pippi-mascot-laptop.png', import.meta.url).href;

export const PippiMascot: React.FC<PippiMascotProps> = ({
  className = '',
  size = 120,
  mood = 'thinking',
}) => {
  const displaySize = Math.round(size * 1.1);
  const mascotImage =
    mood === 'waving' || mood === 'celebrating' ? wavingMascotImage : laptopMascotImage;

  return (
    <img
      src={mascotImage}
      alt="Pippi mascot"
      width={displaySize}
      height={displaySize}
      draggable={false}
      className={`select-none filter drop-shadow-sm ${className}`}
    />
  );
};
