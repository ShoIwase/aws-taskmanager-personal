<script setup lang="ts">
</script>

<template>
  <div>
    <h1 class="page-title">ヘルプ</h1>

    <section class="section">
      <h2 class="section-title">はじめに</h2>
      <p>TaskManager は、ワークスペース単位でタスクを管理・共有できるアプリです。チームメンバーを招待してリアルタイムに作業状況を共有できます。</p>
    </section>

    <section class="section">
      <h2 class="section-title">ワークスペース</h2>
      <ul class="help-list">
        <li>「ワークスペース」はプロジェクトやチームの単位です。</li>
        <li>ワークスペースを作成して、メンバーを招待できます。</li>
        <li>メンバーのロールは <strong>owner / admin / member / viewer</strong> から選べます。</li>
        <li>ワークスペース設定でカテゴリ・タグを管理できます。</li>
      </ul>
    </section>

    <section class="section">
      <h2 class="section-title">タスク管理</h2>
      <ul class="help-list">
        <li>タスクにはステータス（未着手 / 進行中 / レビュー中 / 完了 / キャンセル）を設定できます。</li>
        <li>優先度（なし / 低 / 中 / 高 / 緊急）で重要度を管理できます。</li>
        <li>期限、カテゴリ、タグ、担当者を設定できます。</li>
        <li>タスク一覧で「自分のタスク」を絞り込んで自分に割り当てられたタスクを確認できます。</li>
        <li>キーワード検索でタスクタイトル・説明を横断検索できます。</li>
        <li>タスク詳細からコメントを追加できます。</li>
      </ul>
    </section>

    <section class="section">
      <h2 class="section-title">リアルタイム更新</h2>
      <ul class="help-list">
        <li>タスク一覧画面ではWebSocketを使ってリアルタイムに更新を受信します。</li>
        <li>画面右上の「● リアルタイム」インジケーターで接続状況を確認できます。</li>
      </ul>
    </section>

    <section class="section">
      <h2 class="section-title">Discord 通知</h2>
      <ul class="help-list">
        <li>ワークスペース設定から Discord Webhook URL を設定することで通知を受け取れます。</li>
        <li>通知するイベント（タスク割当・コメント追加など）を個別に選択できます。</li>
        <li>「テスト送信」ボタンで設定が正しいか確認できます。</li>
      </ul>
    </section>

    <section class="section">
      <h2 class="section-title">通知</h2>
      <ul class="help-list">
        <li>アプリ内通知はサイドバーの「🔔 通知」から確認できます。</li>
        <li>通知はまとめて既読にすることもできます。</li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.page-title { font-size: 1.25rem; font-weight: 700; margin: 0 0 1.25rem; color: var(--color-heading); }

.section {
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: 8px;
  padding: 1.25rem;
  margin-bottom: 1rem;
}
.section-title { font-size: 0.95rem; font-weight: 700; margin: 0 0 0.75rem; color: var(--color-heading); }

p { font-size: 0.875rem; color: var(--color-text); margin: 0; line-height: 1.6; }

.help-list {
  margin: 0;
  padding-left: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}
.help-list li { font-size: 0.875rem; color: var(--color-text); line-height: 1.5; }
</style>
