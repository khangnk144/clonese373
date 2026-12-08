export interface ProfileMedia {
  avatarUrl?: string;
  coverUrl?: string;
  coverPreset?: string;
}

export const COVER_PRESETS: { id: string; label: string; className: string }[] = [
  {
    id: 'blush',
    label: 'Hồng phấn',
    className: 'bg-gradient-to-r from-blush-200 via-lavender-100 to-peach-100',
  },
  {
    id: 'lavender',
    label: 'Oải hương',
    className: 'bg-gradient-to-r from-indigo-100 via-purple-100 to-pink-100',
  },
  {
    id: 'mint',
    label: 'Bạc hà',
    className: 'bg-gradient-to-r from-emerald-100 via-teal-50 to-sky-100',
  },
  {
    id: 'sunset',
    label: 'Hoàng hôn',
    className: 'bg-gradient-to-r from-amber-100 via-rose-100 to-blush-200',
  },
];

export const PROFILE_MEDIA_EVENT = 'cozyspeak:profile-media';

const storageKey = (userId: string) => `cozyspeak_profile_media_${userId}`;

export function loadProfileMedia(userId: string): ProfileMedia {
  try {
    const raw = window.localStorage.getItem(storageKey(userId));
    if (!raw) return {};
    const parsed = JSON.parse(raw) as unknown;
    if (parsed && typeof parsed === 'object') {
      return parsed as ProfileMedia;
    }
  } catch {
    // ignore corrupted local storage
  }
  return {};
}

export function saveProfileMedia(userId: string, media: ProfileMedia): boolean {
  try {
    window.localStorage.setItem(storageKey(userId), JSON.stringify(media));
    window.dispatchEvent(new CustomEvent(PROFILE_MEDIA_EVENT, { detail: { userId, media } }));
    return true;
  } catch {
    return false;
  }
}

export function resizeImageToDataUrl(
  file: File,
  maxWidth: number,
  maxHeight: number,
  quality = 0.85,
): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error('Không đọc được tệp ảnh.'));
    reader.onload = () => {
      const img = new Image();
      img.onerror = () => reject(new Error('Tệp không phải là ảnh hợp lệ.'));
      img.onload = () => {
        const scale = Math.min(1, maxWidth / img.width, maxHeight / img.height);
        const width = Math.max(1, Math.round(img.width * scale));
        const height = Math.max(1, Math.round(img.height * scale));
        const canvas = document.createElement('canvas');
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext('2d');
        if (!ctx) {
          reject(new Error('Trình duyệt không hỗ trợ xử lý ảnh.'));
          return;
        }
        ctx.drawImage(img, 0, 0, width, height);
        resolve(canvas.toDataURL('image/jpeg', quality));
      };
      img.src = String(reader.result);
    };
    reader.readAsDataURL(file);
  });
}
