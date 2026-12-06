/** Client mirror of the server rules in agent/auth/registration.py (the server stays the authority). */
export interface RegisterForm {
  displayName: string;
  username: string;
  password: string;
  confirm: string;
}

export type RegisterErrors = Partial<Record<keyof RegisterForm, string>>;

const USERNAME = /^[a-z][a-z0-9._]{2,31}$/;

export function validateRegister(f: RegisterForm): RegisterErrors {
  const errors: RegisterErrors = {};
  const name = f.displayName.trim().replace(/\s+/g, ' ');
  if (name.length < 2 || name.length > 60) errors.displayName = 'Họ và tên cần từ 2 đến 60 ký tự.';
  const user = f.username.trim().toLowerCase();
  if (!USERNAME.test(user))
    errors.username = 'Tên đăng nhập 3-32 ký tự: chữ thường, số, dấu chấm hoặc gạch dưới, bắt đầu bằng chữ cái.';
  if (f.password.length < 8 || f.password.length > 200) errors.password = 'Mật khẩu cần từ 8 đến 200 ký tự.';
  else if (f.password.toLowerCase() === user) errors.password = 'Mật khẩu không được trùng tên đăng nhập.';
  if (f.confirm !== f.password) errors.confirm = 'Mật khẩu nhập lại chưa khớp.';
  return errors;
}
