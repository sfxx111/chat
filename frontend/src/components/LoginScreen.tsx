import { FormEvent, useState } from "react";
import { LogIn } from "lucide-react";

import { BrandMark } from "./BrandMark";


interface LoginScreenProps {
  loading: boolean;
  error: string | null;
  onLogin: (username: string, password: string) => void;
}


export function LoginScreen({ loading, error, onLogin }: LoginScreenProps) {
  const [username, setUsername] = useState("demo");
  const [password, setPassword] = useState("demo123");

  function submit(event: FormEvent) {
    event.preventDefault();
    if (username.trim() && password) onLogin(username.trim(), password);
  }

  return (
    <main className="login-page">
      <form className="login-form" onSubmit={submit}>
        <div className="login-brand">
          <BrandMark size="large" />
          <div><strong>研效 AI</strong><span>AI Dev Assistant</span></div>
        </div>
        <h1>登录</h1>
        <label>
          <span>用户名</span>
          <input value={username} autoComplete="username" disabled={loading} onChange={(event) => setUsername(event.target.value)} />
        </label>
        <label>
          <span>密码</span>
          <input type="password" value={password} autoComplete="current-password" disabled={loading} onChange={(event) => setPassword(event.target.value)} />
        </label>
        {error && <p className="login-error" role="alert">{error}</p>}
        <button type="submit" disabled={loading || !username.trim() || !password}>
          <LogIn size={17} /> {loading ? "正在登录" : "登录"}
        </button>
        <p className="login-demo">演示账号：demo / demo123</p>
      </form>
    </main>
  );
}
