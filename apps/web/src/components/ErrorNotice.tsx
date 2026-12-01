export function ErrorNotice({ message }: { message: string }) {
  return (
    <div className="alert" role="alert">
      <strong>연결 상태 확인</strong>
      <span>{message}</span>
    </div>
  );
}
