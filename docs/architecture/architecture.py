"""README のアーキテクチャ図を生成する。

AWS 公式アイコン（Architecture Icons）を同梱した `diagrams` ライブラリを使う。
graphviz が必要（macOS: `brew install graphviz`）。

    python3 -m venv /tmp/diagrams && /tmp/diagrams/bin/pip install diagrams
    /tmp/diagrams/bin/python docs/architecture/architecture.py

出力: docs/architecture/architecture.png
"""

from pathlib import Path

from diagrams import Cluster, Diagram, Edge
from diagrams.aws.compute import LambdaFunction
from diagrams.aws.database import DynamodbTable
from diagrams.aws.general import Users
from diagrams.aws.integration import EventbridgeScheduler
from diagrams.aws.management import Cloudformation
from diagrams.aws.mobile import APIGateway
from diagrams.aws.network import CloudFront, Route53
from diagrams.aws.security import Cognito
from diagrams.aws.storage import S3
from diagrams.onprem.ci import GithubActions
from diagrams.programming.framework import Vue
from diagrams.saas.chat import Discord

FONT = "Hiragino Sans"
OUT = Path(__file__).with_name("architecture")

graph_attr = {
    "fontname": FONT,
    "fontsize": "22",
    "pad": "0.4",
    "nodesep": "0.8",
    "ranksep": "0.9",
    "splines": "spline",
    "bgcolor": "white",
}
node_attr = {"fontname": FONT, "fontsize": "13"}
edge_attr = {"fontname": FONT, "fontsize": "11"}
cluster_attr = {"fontname": FONT, "fontsize": "15", "margin": "16"}


def same_rank(cluster, *nodes):
    """クラスタ内のノードを横一列に並べる（dot はクラスタ自体の rank=same を無視するため）。"""
    ids = "; ".join(f'"{n._id}"' for n in nodes)
    cluster.dot.body.append(f"{{rank=same; {ids}}}")


# 色覚に頼らないよう、線は色を変えずラベルと線種で区別する
# 実線: リクエストとデータの流れ / 点線: デプロイ
deploy = {"style": "dashed"}

with Diagram(
    "AWS TaskManager",
    filename=str(OUT),
    outformat="png",
    show=False,
    direction="TB",
    graph_attr=graph_attr,
    node_attr=node_attr,
    edge_attr=edge_attr,
):
    browser = Users("ブラウザ")

    with Cluster("AWS（CloudFormation + SAM）", graph_attr=cluster_attr):
        with Cluster("フロントエンド", graph_attr=cluster_attr) as front:
            dns = Route53("Route 53")
            cdn = CloudFront("CloudFront\nOAC")
            spa = S3("S3\nVue 3 SPA")
            same_rank(front, dns, cdn, spa)

        with Cluster("API", graph_attr=cluster_attr) as api_cluster:
            auth = Cognito("Cognito\nユーザープール")
            rest = APIGateway("API Gateway\nREST\nCognito オーソライザー")
            ws = APIGateway("API Gateway\nWebSocket")
            same_rank(api_cluster, auth, rest, ws)

        with Cluster("Lambda（Python 3.12）", graph_attr=cluster_attr) as fns:
            rest_fn = LambdaFunction("REST API\nタスク・ワークスペース")
            ws_fn = LambdaFunction("WebSocket\n接続管理")
            scheduler = EventbridgeScheduler("EventBridge\nScheduler\n5 分ごと")
            reminder_fn = LambdaFunction("リマインダー")
            same_rank(fns, rest_fn, ws_fn, scheduler, reminder_fn)

        with Cluster("DynamoDB（オンデマンド）", graph_attr=cluster_attr) as data:
            tables = DynamodbTable("Tasks・Workspaces・\nComments など 11 テーブル")
            conns = DynamodbTable("Connections\nWebSocket 接続")
            same_rank(data, tables, conns)

        cfn = Cloudformation("CloudFormation\nSAM")

    discord = Discord("Discord\nWebhook")
    gha = GithubActions("GitHub Actions\nOIDC")

    # フロントエンド配信
    browser >> Edge(label="HTTPS") >> dns >> cdn >> spa

    # REST
    browser >> Edge(label="サインイン") >> auth
    browser >> Edge(label="REST + JWT") >> rest
    rest >> Edge(label="JWT 検証") >> auth
    rest >> rest_fn >> tables

    # リアルタイム
    browser >> Edge(label="WSS") >> ws
    ws >> ws_fn >> conns
    rest_fn >> Edge(label="変更を push") >> ws

    # リマインダー
    scheduler >> reminder_fn
    reminder_fn >> tables
    reminder_fn >> Edge(label="期限の通知") >> discord

    # 段の中の左右の並びを固定する（REST の列・WebSocket の列が段ごとに入れ替わって交差しないように）
    order = {"style": "invis"}
    rest >> Edge(**order) >> ws >> Edge(**order) >> auth
    rest_fn >> Edge(**order) >> ws_fn
    tables >> Edge(**order) >> conns

    # デプロイ（main への push）
    gha >> Edge(label="deploy", **deploy) >> cfn
