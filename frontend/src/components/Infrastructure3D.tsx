// AI生成
import { useMemo, useRef, useState, Suspense } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { OrbitControls, Html, Line, Float, Stars, Edges, RoundedBox } from "@react-three/drei";
import * as THREE from "three";

/* ---------- Types ---------- */

export interface GraphNode {
  id: string;
  type: string;
  name: string;
  category: ResourceCategory;
  provider: string;
  attributes?: Record<string, unknown>;
}

export interface GraphEdge { from: string; to: string; }
export interface GraphData { nodes: GraphNode[]; edges: GraphEdge[]; }

export type ResourceCategory =
  | "vpc" | "subnet" | "security" | "compute" | "database"
  | "loadbalancer" | "cdn" | "eip" | "storage" | "blockstorage"
  | "routetable" | "nat" | "dns" | "apigateway" | "mq" | "cache"
  | "container" | "serverless" | "autoscaling" | "monitor"
  | "iam" | "kms" | "vpn" | "ai" | "bigdata" | "stream" | "other";

/* ---------- Category detection ---------- */

function detectCategory(tfType: string): ResourceCategory {
  const t = tfType.toLowerCase();
  if (t.includes("vpc") && !t.includes("subnet") && !t.includes("gateway") && !t.includes("eip") && !t.includes("route")) return "vpc";
  if (t.includes("subnet")) return "subnet";
  if (t.includes("security_group") || t.includes("secgroup")) return "security";
  if (t.includes("rds") || t.includes("db_instance") || t.includes("database")) return "database";
  if (t.includes("lb") || t.includes("elb") || t.includes("load_balancer") || t.includes("loadbalancer") || t.includes("slb")) return "loadbalancer";
  if (t.includes("cdn")) return "cdn";
  if (t.includes("eip") || t.includes("elastic_ip")) return "eip";
  if (t.includes("s3") || t.includes("obs") || t.includes("bucket") || t.includes("oss")) return "storage";
  if (t.includes("ebs") || t.includes("volume") || t.includes("disk") || t.includes("cloud_drive")) return "blockstorage";
  if (t.includes("route_table") || t.includes("routetable")) return "routetable";
  if (t.includes("nat") && t.includes("gateway")) return "nat";
  if (t.includes("dns") || t.includes("record")) return "dns";
  if (t.includes("api_gateway") || t.includes("apigateway") || t.includes("api_gw")) return "apigateway";
  if (t.includes("mq") || t.includes("kafka") || t.includes("queue") || t.includes("mns") || t.includes("rocketmq")) return "mq";
  if (t.includes("redis") || t.includes("memcached") || t.includes("cache") || t.includes("dcs")) return "cache";
  if (t.includes("container") || t.includes("docker") || t.includes("image") || t.includes("cce") || t.includes("k8s")) return "container";
  if (t.includes("function") || t.includes("lambda") || t.includes("serverless") || t.includes("fc")) return "serverless";
  if (t.includes("autoscaling") || t.includes("auto_scaling") || t.includes("asg")) return "autoscaling";
  if (t.includes("monitor") || t.includes("cloudwatch") || t.includes("log") || t.includes("alarm") || t.includes("ces")) return "monitor";
  if (t.includes("iam") || t.includes("user") || t.includes("role") || t.includes("policy") || t.includes("account")) return "iam";
  if (t.includes("kms") || t.includes("key") || t.includes("secret") || t.includes("encryption")) return "kms";
  if (t.includes("vpn") || t.includes("direct_connect") || t.includes("dedicated") || t.includes("tunnel") || t.includes("ipsec")) return "vpn";
  if (t.includes("ai") || t.includes("ml") || t.includes("machine_learning") || t.includes("model") || t.includes("inference")) return "ai";
  if (t.includes("emr") || t.includes("hadoop") || t.includes("spark") || t.includes("data_warehouse") || t.includes("maxcompute") || t.includes("dws")) return "bigdata";
  if (t.includes("stream") || t.includes("flink") || t.includes("dataflow") || t.includes("dis")) return "stream";
  if (t.includes("instance") || t.includes("ecs") || t.includes("ec2") || t.includes("vm")) return "compute";
  if (t.includes("gateway") || t.includes("route")) return "apigateway";
  return "other";
}

/* ---------- Color system ---------- */

interface ColorSet {
  vpc: string; subnet: string; security: string; compute: string; database: string;
  loadbalancer: string; cdn: string; eip: string; storage: string; blockstorage: string;
  routetable: string; nat: string; dns: string; apigateway: string; mq: string; cache: string;
  container: string; serverless: string; autoscaling: string; monitor: string;
  iam: string; kms: string; vpn: string; ai: string; bigdata: string; stream: string;
  other: string; connection: string;
}

const AWS_COLORS: ColorSet = {
  vpc: "#FF9900", subnet: "#FFB84D", security: "#FFD180", compute: "#FF6600",
  database: "#FF7F50", loadbalancer: "#FFA500", cdn: "#FFCC66", eip: "#FFE082",
  storage: "#FF8A65", blockstorage: "#FF7043", routetable: "#FFB74D", nat: "#FFCA28",
  dns: "#FFD54F", apigateway: "#FFC107", mq: "#FF9800", cache: "#FF5722",
  container: "#FFAB40", serverless: "#FF6E40", autoscaling: "#FF8A65", monitor: "#FF7043",
  iam: "#FFB300", kms: "#FFA000", vpn: "#FFC400", ai: "#FF6500", bigdata: "#FF7E00",
  stream: "#FF9100", other: "#FF9900", connection: "#546E7A",
};

const HUAWEI_COLORS: ColorSet = {
  vpc: "#E53935", subnet: "#EF5350", security: "#EF9A9A", compute: "#FF5252",
  database: "#FF8A80", loadbalancer: "#E53935", cdn: "#FFCDD2", eip: "#FFAB91",
  storage: "#FF5252", blockstorage: "#FF8A65", routetable: "#EF9A9A", nat: "#FFCCBC",
  dns: "#FFE0B2", apigateway: "#FFAB91", mq: "#FF7043", cache: "#FF5722",
  container: "#E53935", serverless: "#FF5252", autoscaling: "#FF8A80", monitor: "#FF7043",
  iam: "#FFB300", kms: "#FFA000", vpn: "#FF8A65", ai: "#D50000", bigdata: "#C62828",
  stream: "#E53935", other: "#C62828", connection: "#546E7A",
};

const DOCKER_COLORS: ColorSet = {
  vpc: "#2196F3", subnet: "#64B5F6", security: "#90CAF9", compute: "#1976D2",
  database: "#1565C0", loadbalancer: "#1E88E5", cdn: "#BBDEFB", eip: "#BBDEFB",
  storage: "#1565C0", blockstorage: "#0D47A1", routetable: "#64B5F6", nat: "#90CAF9",
  dns: "#BBDEFB", apigateway: "#42A5F5", mq: "#1976D2", cache: "#2196F3",
  container: "#1976D2", serverless: "#0288D1", autoscaling: "#03A9F4", monitor: "#039BE5",
  iam: "#0288D1", kms: "#01579B", vpn: "#42A5F5", ai: "#00BCD4", bigdata: "#0288D1",
  stream: "#03A9F4", other: "#2196F3", connection: "#546E7A",
};

const DEFAULT_COLORS: ColorSet = {
  vpc: "#9C27B0", subnet: "#BA68C8", security: "#CE93D8", compute: "#7B1FA2",
  database: "#6A1B9A", loadbalancer: "#8E24AA", cdn: "#C4A6E0", eip: "#C4A6E0",
  storage: "#6A1B9A", blockstorage: "#4A148C", routetable: "#BA68C8", nat: "#CE93D8",
  dns: "#E1BEE7", apigateway: "#AB47BC", mq: "#7B1FA2", cache: "#E040FB",
  container: "#7B1FA2", serverless: "#AA00FF", autoscaling: "#D500F9", monitor: "#7C4DFF",
  iam: "#B388FF", kms: "#651FFF", vpn: "#9575CD", ai: "#7C4DFF", bigdata: "#6A1B9A",
  stream: "#9C27B0", other: "#9C27B0", connection: "#546E7A",
};

function getColors(provider: string): ColorSet {
  const p = provider.toLowerCase();
  if (p === "aws") return AWS_COLORS;
  if (p === "huaweicloud" || p === "huawei") return HUAWEI_COLORS;
  if (p === "docker") return DOCKER_COLORS;
  return DEFAULT_COLORS;
}

function colorForCategory(cat: ResourceCategory, colors: ColorSet): string {
  return colors[cat];
}

/* ---------- Node positioning ---------- */

interface PositionedNode extends GraphNode {
  position: [number, number, number];
  color: string;
}

function layoutNodes(nodes: GraphNode[], _edges: GraphEdge[], colors: ColorSet): PositionedNode[] {
  const result: PositionedNode[] = [];
  const placed = new Set<string>();

  const place = (cat: ResourceCategory, radius: number, y: number, phase: number) => {
    const catNodes = nodes.filter((n) => n.category === cat);
    catNodes.forEach((n, i) => {
      const angle = (i / Math.max(catNodes.length, 1)) * Math.PI * 2 + phase;
      result.push({ ...n, position: [Math.cos(angle) * radius, y, Math.sin(angle) * radius], color: colorForCategory(n.category, colors) });
      placed.add(n.id);
    });
  };

  const placeLine = (cat: ResourceCategory, y: number, z: number, spacing: number) => {
    const catNodes = nodes.filter((n) => n.category === cat);
    catNodes.forEach((n, i) => {
      result.push({ ...n, position: [(i - (catNodes.length - 1) / 2) * spacing, y, z], color: colorForCategory(n.category, colors) });
      placed.add(n.id);
    });
  };

  place("vpc", 0, 0, 0);
  const vpcNodes = nodes.filter((n) => n.category === "vpc");
  vpcNodes.forEach((n, i) => {
    result.push({ ...n, position: [i * 8 - (vpcNodes.length - 1) * 4, 0, 0], color: colorForCategory(n.category, colors) });
    placed.add(n.id);
  });

  place("subnet", 4, -1, 0);
  place("security", 3.5, 2, 0);
  place("compute", 6, 0.5, 0);
  place("database", 5, -2, Math.PI / 4);
  placeLine("loadbalancer", 4, 0, 4);
  placeLine("eip", 3.5, -6, 3);
  place("storage", 7, -3, Math.PI / 2);
  place("blockstorage", 6.5, -3.5, Math.PI / 2);
  placeLine("apigateway", 1, 7, 5);
  placeLine("nat", 1, -7, 4);
  place("cdn", 8, 4, 0);
  place("routetable", 5, 1, Math.PI);
  place("dns", 4, 4, Math.PI / 3);
  place("mq", 6, 2, Math.PI / 6);
  place("cache", 5, 3, Math.PI / 2);
  place("container", 7, 0, Math.PI / 4);
  place("serverless", 5.5, 2.5, Math.PI);
  place("autoscaling", 6, 1.5, Math.PI / 3);
  place("monitor", 6, -1, Math.PI * 1.5);
  place("iam", 4.5, 3, Math.PI * 1.2);
  place("kms", 4.5, -2.5, Math.PI * 1.2);
  place("vpn", 7, 2, Math.PI * 1.5);
  place("ai", 7, -2, Math.PI / 6);
  place("bigdata", 8, -1, Math.PI * 1.7);
  place("stream", 7.5, 1, Math.PI * 1.8);

  const otherNodes = nodes.filter((n) => !placed.has(n.id));
  otherNodes.forEach((n, i) => {
    const angle = (i / Math.max(otherNodes.length, 1)) * Math.PI * 2;
    result.push({ ...n, position: [Math.cos(angle) * 9, 0, Math.sin(angle) * 9], color: colorForCategory(n.category, colors) });
  });
  return result;
}

/* ---------- Tech-style material helper ---------- */

function TechMaterial({ color, hovered, wireframe }: { color: string; hovered: boolean; wireframe?: boolean }) {
  return (
    <meshStandardMaterial
      color={color}
      emissive={color}
      emissiveIntensity={hovered ? 1.2 : 0.6}
      metalness={0.8}
      roughness={0.2}
      transparent
      opacity={wireframe ? 0.3 : 0.85}
      wireframe={wireframe}
    />
  );
}

/* ---------- Glow shell (fresnel-like edge glow) ---------- */

function GlowShell({ color, scale }: { color: string; scale: number }) {
  return (
    <mesh scale={scale}>
      <sphereGeometry args={[1, 16, 16]} />
      <meshBasicMaterial color={color} transparent opacity={0.08} side={THREE.BackSide} />
    </mesh>
  );
}

/* ---------- 3D Shape components ---------- */

/* ---------- Tech ring (rotating glowing torus on top) ---------- */

function TechRing({ color, radius, y }: { color: string; radius: number; y: number }) {
  const ref = useRef<THREE.Mesh>(null);
  useFrame((_, delta) => {
    if (ref.current) ref.current.rotation.z += delta * 0.6;
  });
  return (
    <mesh ref={ref} position={[0, y, 0]} rotation={[Math.PI / 2, 0, 0]}>
      <torusGeometry args={[radius, 0.04, 8, 48]} />
      <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.0} toneMapped={false} />
    </mesh>
  );
}

/* ---------- Tech base (hexagonal platform) ---------- */

function TechBase({ color, radius }: { color: string; radius: number }) {
  return (
    <mesh position={[0, -1.2, 0]} rotation={[-Math.PI / 2, 0, 0]}>
      <cylinderGeometry args={[radius, radius, 0.08, 6]} />
      <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.6} transparent opacity={0.4} metalness={0.9} roughness={0.3} />
    </mesh>
  );
}

/* ---------- Glowing strip helper (for server slots, container panels, etc.) ---------- */

function GlowStrip({ color, position, args, rotation }: { color: string; position: [number, number, number]; args: [number, number, number]; rotation?: [number, number, number] }) {
  return (
    <mesh position={position} rotation={rotation}>
      <boxGeometry args={args} />
      <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.8} transparent opacity={0.7} toneMapped={false} />
    </mesh>
  );
}

/* ---------- Node shape (service-representative design) ---------- */

export function NodeShape({ category, color, hovered }: { category: ResourceCategory; color: string; hovered: boolean }) {
  const scale = hovered ? 1.15 : 1;
  const edgeColor = hovered ? "#ffffff" : color;

  switch (category) {
    /* 1. Database — 3 stacked cylinders (classic DB icon) */
    case "database":
      return (
        <group scale={scale}>
          {[0, 1, 2].map((i) => {
            const y = -0.5 + i * 0.5;
            return (
              <mesh key={i} position={[0, y, 0]}>
                <cylinderGeometry args={[0.75, 0.75, 0.45, 32]} />
                <meshStandardMaterial
                  color={color}
                  metalness={0.1}
                  roughness={0.6}
                  emissive={color}
                  emissiveIntensity={hovered ? 0.2 : 0.06}
                  transparent
                  opacity={0.85}
                />
                <Edges color="#999999" scale={1.01} threshold={30} />
              </mesh>
            );
          })}
        </group>
      );
    /* 2. Compute — server chassis with screen on top */
    case "compute":
      return (
        <group scale={scale}>
          {/* Server chassis - upper section (dark gray) */}
          <RoundedBox args={[0.7, 0.55, 0.55]} radius={0.06} smoothness={4} position={[-0.5, 0.2, 0]}>
            <meshStandardMaterial color="#3A3A3A" metalness={0.15} roughness={0.6} flatShading />
            <Edges color="#555555" scale={1.01} threshold={30} />
          </RoundedBox>
          {/* Server chassis - lower section (darker gray) */}
          <RoundedBox args={[0.7, 0.55, 0.55]} radius={0.06} smoothness={4} position={[-0.5, -0.42, 0]}>
            <meshStandardMaterial color="#2A2A2A" metalness={0.15} roughness={0.6} flatShading />
            <Edges color="#555555" scale={1.01} threshold={30} />
          </RoundedBox>
          {/* Thin horizontal slot lines on chassis front */}
          {[-0.55, -0.35, -0.1, 0.05, 0.3].map((y) => (
            <mesh key={y} position={[-0.5, y, 0.28]}>
              <boxGeometry args={[0.5, 0.012, 0.008]} />
              <meshStandardMaterial color="#FFFFFF" />
            </mesh>
          ))}
          {/* Green status dot on top of chassis */}
          <mesh position={[-0.5, 0.42, 0.28]}>
            <sphereGeometry args={[0.04, 16, 16]} />
            <meshStandardMaterial color="#8FBC8F" emissive="#8FBC8F" emissiveIntensity={0.4} />
          </mesh>
          {/* Monitor frame beside the chassis - same size as chassis, no outline */}
          <RoundedBox args={[0.7, 1.1, 0.05]} radius={0.04} smoothness={4} position={[0.55, -0.11, 0]}>
            <meshStandardMaterial color="#555555" metalness={0.2} roughness={0.5} flatShading />
          </RoundedBox>
          {/* Screen display surface (gray) */}
          <mesh position={[0.55, -0.11, 0.03]}>
            <planeGeometry args={[0.6, 1.0]} />
            <meshStandardMaterial color="#777777" emissive="#666666" emissiveIntensity={0.15} />
          </mesh>
          {/* Monitor stand/neck */}
          <mesh position={[0.55, -0.72, 0]}>
            <boxGeometry args={[0.06, 0.15, 0.04]} />
            <meshStandardMaterial color="#2A2A2A" />
          </mesh>
          {/* Monitor base */}
          <RoundedBox args={[0.25, 0.03, 0.12]} radius={0.01} smoothness={4} position={[0.55, -0.82, 0]}>
            <meshStandardMaterial color="#2A2A2A" />
          </RoundedBox>
        </group>
      );
    /* 3. Security — shield with checkmark */
    case "security":
      return (
        <group scale={scale}>
          {(() => {
            const rPts: [number, number][] = [
              [0, 0.70], [0.5, 0.85], [0.72, 0.62], [0.68, 0.22], [0.5, -0.12], [0.28, -0.42], [0, -0.78],
            ];
            const full: [number, number][] = [...rPts];
            for (let i = rPts.length - 2; i >= 0; i--) full.push([-rPts[i][0], rPts[i][1]]);
            const mkShape = (sc: number) => {
              const s = new THREE.Shape();
              s.moveTo(full[0][0] * sc, full[0][1] * sc);
              for (let i = 1; i < full.length; i++) s.lineTo(full[i][0] * sc, full[i][1] * sc);
              s.closePath(); return s;
            };
            const opt = { depth: 0.12, bevelEnabled: false };
            const oLine: [number, number, number][] = full.map(([x, y]) => [x, y, 0.14]);
            oLine.push([oLine[0][0], oLine[0][1], oLine[0][2]]);
            const iLine: [number, number, number][] = full.map(([x, y]) => [x * 0.82, y * 0.82, 0.14]);
            iLine.push([iLine[0][0], iLine[0][1], iLine[0][2]]);
            return (
              <>
                <mesh position={[0, 0, -0.06]}><extrudeGeometry args={[mkShape(1.0), opt]} /><meshStandardMaterial color="#F0E6D6" flatShading metalness={0.1} roughness={0.5} transparent opacity={0.9} /></mesh>
                <mesh position={[0, 0, -0.03]}><extrudeGeometry args={[mkShape(0.82), opt]} /><meshStandardMaterial color="#FF8C00" flatShading metalness={0.1} roughness={0.5} transparent opacity={0.88} /></mesh>
                <Line points={oLine} color="#E0D6CC" lineWidth={1.5} />
                <Line points={iLine} color="#E65100" lineWidth={1} />
              </>
            );
          })()}
          <mesh position={[-0.08, -0.02, 0.15]} rotation={[0, 0, Math.PI / 4]}>
            <RoundedBox args={[0.08, 0.18, 0.05]} radius={0.02} smoothness={4}>
              <meshStandardMaterial color="#FFFFFF" emissive="#FFFFFF" emissiveIntensity={0.3} />
            </RoundedBox>
          </mesh>
          <mesh position={[0.1, 0.07, 0.15]} rotation={[0, 0, -Math.PI / 4]}>
            <RoundedBox args={[0.08, 0.32, 0.05]} radius={0.02} smoothness={4}>
              <meshStandardMaterial color="#FFFFFF" emissive="#FFFFFF" emissiveIntensity={0.3} />
            </RoundedBox>
          </mesh>
        </group>
      );
    /* 4. Storage — bucket with object dropping in */
    case "storage":
      return (
        <group scale={scale}>
          {/* Bucket body - wider at top, narrower at bottom (AWS S3 green) */}
          <mesh position={[0, -0.1, 0]}>
            <cylinderGeometry args={[0.85, 0.6, 1.0, 32]} />
            <meshStandardMaterial color="#3F8624" metalness={0.1} roughness={0.6} flatShading transparent opacity={0.9} />
            <Edges color="#FFFFFF" scale={1.01} threshold={30} />
          </mesh>
          {/* Bucket rim/opening at top */}
          <mesh position={[0, 0.42, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <torusGeometry args={[0.85, 0.04, 16, 32]} />
            <meshStandardMaterial color="#FFFFFF" metalness={0.1} roughness={0.5} />
          </mesh>
          {/* Handle arc on top (semi-circle) */}
          <mesh position={[0, 0.42, 0]}>
            <torusGeometry args={[0.4, 0.03, 16, 32, Math.PI]} />
            <meshStandardMaterial color="#FFFFFF" metalness={0.1} roughness={0.5} />
          </mesh>
        </group>
      );
    /* 5. Block Storage — hard disk with platter and read/write head */
    case "blockstorage":
      return (
        <group scale={scale}>
          <mesh rotation={[-Math.PI / 2, 0, 0]}>
            <cylinderGeometry args={[0.9, 0.9, 0.15, 32]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.02} threshold={15} />
          </mesh>
          <mesh position={[0, 0.09, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <torusGeometry args={[0.5, 0.02, 8, 32]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.0} toneMapped={false} />
          </mesh>
          <mesh position={[0, 0.1, 0]}>
            <cylinderGeometry args={[0.1, 0.1, 0.2, 12]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <mesh position={[0.35, 0.2, 0]} rotation={[0, 0, -Math.PI / 6]}>
            <boxGeometry args={[0.7, 0.06, 0.08]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.8} toneMapped={false} />
          </mesh>
          <mesh position={[0.65, 0.2, 0]}>
            <cylinderGeometry args={[0.08, 0.08, 0.15, 8]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.0} toneMapped={false} />
          </mesh>
          <mesh position={[0.05, 0.2, 0]}>
            <boxGeometry args={[0.06, 0.04, 0.06]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.5} toneMapped={false} />
          </mesh>
          <GlowShell color={color} scale={1.3} />
        </group>
      );
    /* 6. Load Balancer — balance scale with two pans */
    case "loadbalancer":
      return (
        <group scale={scale}>
          <mesh position={[0, -0.3, 0]}>
            <cylinderGeometry args={[0.06, 0.08, 1.4, 8]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <mesh position={[0, 0.45, 0]}>
            <boxGeometry args={[1.8, 0.06, 0.06]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <mesh position={[-0.7, 0.3, 0]}>
            <cylinderGeometry args={[0.02, 0.02, 0.3, 6]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.0} toneMapped={false} />
          </mesh>
          <mesh position={[-0.7, 0.15, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <cylinderGeometry args={[0.3, 0.3, 0.04, 16]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.02} threshold={15} />
          </mesh>
          <mesh position={[0.7, 0.3, 0]}>
            <cylinderGeometry args={[0.02, 0.02, 0.3, 6]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.0} toneMapped={false} />
          </mesh>
          <mesh position={[0.7, 0.15, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <cylinderGeometry args={[0.3, 0.3, 0.04, 16]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.02} threshold={15} />
          </mesh>
          <mesh position={[0, 0.55, 0]}>
            <sphereGeometry args={[0.1, 12, 12]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.0} toneMapped={false} />
          </mesh>
          <GlowShell color={color} scale={1.4} />
        </group>
      );
    /* 7. CDN — globe with node connections */
    case "cdn":
      return (
        <group scale={scale}>
          <mesh>
            <sphereGeometry args={[0.8, 20, 20]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.3} transparent opacity={0.2} wireframe />
          </mesh>
          <mesh>
            <sphereGeometry args={[0.78, 16, 16]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.1} transparent opacity={0.08} />
          </mesh>
          <mesh rotation={[-Math.PI / 2, 0, 0]}>
            <torusGeometry args={[0.8, 0.015, 8, 32]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <mesh>
            <torusGeometry args={[0.8, 0.015, 8, 32]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          {[[0.8, 0, 0], [-0.8, 0, 0], [0, 0.8, 0], [0, -0.8, 0], [0, 0, 0.8], [0, 0, -0.8]].map((p, i) => (
            <mesh key={i} position={p as [number, number, number]}>
              <sphereGeometry args={[0.08, 8, 8]} />
              <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.5} toneMapped={false} />
            </mesh>
          ))}
          <GlowShell color={color} scale={1.3} />
        </group>
      );
    /* 8. VPC — cloud shape with network topology lines inside */
    case "vpc":
      return (
        <group scale={scale}>
          <mesh position={[-0.4, 0, 0]}>
            <sphereGeometry args={[0.55, 16, 16]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.02} threshold={15} />
          </mesh>
          <mesh position={[0.4, 0, 0]}>
            <sphereGeometry args={[0.55, 16, 16]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.02} threshold={15} />
          </mesh>
          <mesh position={[0, 0.3, 0]}>
            <sphereGeometry args={[0.6, 16, 16]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.02} threshold={15} />
          </mesh>
          <mesh position={[0, -0.2, 0]}>
            <sphereGeometry args={[0.65, 16, 16]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.02} threshold={15} />
          </mesh>
          {[
            [[-0.3, 0.1, 0.4], [0.3, 0.1, 0.4]],
            [[-0.3, -0.1, 0.4], [0.3, -0.1, 0.4]],
            [[0, 0.3, 0.4], [0, -0.2, 0.4]],
          ].map((line, i) => (
            <Line key={i} points={line as [number, number, number][]} color={color} lineWidth={2} />
          ))}
          {[[0, 0.3, 0.45], [-0.3, -0.1, 0.45], [0.3, -0.1, 0.45]].map((p, i) => (
            <mesh key={i} position={p as [number, number, number]}>
              <sphereGeometry args={[0.06, 8, 8]} />
              <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.5} toneMapped={false} />
            </mesh>
          ))}
          <GlowShell color={color} scale={1.5} />
        </group>
      );
    /* 9. Subnet — grid blocks with IP segments */
    case "subnet":
      return (
        <group scale={scale}>
          {[-0.45, 0, 0.45].map((x) =>
            [-0.45, 0, 0.45].map((z) => {
              const highlighted = (x === 0 && z === 0) || (x === -0.45 && z === 0.45);
              return (
                <mesh key={`${x}-${z}`} position={[x, 0, z]}>
                  <boxGeometry args={[0.35, 0.15, 0.35]} />
                  <TechMaterial color={color} hovered={hovered} wireframe={!highlighted} />
                  {highlighted && <Edges color={edgeColor} scale={1.05} threshold={15} />}
                </mesh>
              );
            })
          )}
          <GlowStrip color={color} position={[0, 0.1, 0]} args={[1.2, 0.02, 0.02]} />
          <GlowStrip color={color} position={[0, 0.1, 0]} args={[0.02, 0.02, 1.2]} rotation={[0, Math.PI / 2, 0]} />
          <GlowShell color={color} scale={1.3} />
        </group>
      );
    /* 10. Route Table — signpost pointing multiple directions */
    case "routetable":
      return (
        <group scale={scale}>
          <mesh position={[0, -0.2, 0]}>
            <cylinderGeometry args={[0.05, 0.05, 1.6, 8]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.0} toneMapped={false} />
          </mesh>
          <mesh position={[0.2, 0.4, 0]}>
            <boxGeometry args={[1.0, 0.35, 0.06]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.03} threshold={15} />
          </mesh>
          <mesh position={[0.65, 0.4, 0]} rotation={[0, Math.PI / 2, 0]}>
            <coneGeometry args={[0.15, 0.25, 4]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <mesh position={[-0.2, 0.0, 0]}>
            <boxGeometry args={[1.0, 0.35, 0.06]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.03} threshold={15} />
          </mesh>
          <mesh position={[-0.65, 0.0, 0]} rotation={[0, -Math.PI / 2, 0]}>
            <coneGeometry args={[0.15, 0.25, 4]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <mesh position={[0.15, -0.4, 0]}>
            <boxGeometry args={[0.8, 0.3, 0.06]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.03} threshold={15} />
          </mesh>
          <mesh position={[0.5, -0.4, 0]} rotation={[0, Math.PI / 2, 0]}>
            <coneGeometry args={[0.12, 0.2, 4]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <GlowShell color={color} scale={1.3} />
        </group>
      );
    /* 11. NAT — bidirectional arrow with conversion mark */
    case "nat":
      return (
        <group scale={scale}>
          <mesh>
            <boxGeometry args={[1.6, 0.1, 0.1]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.2} toneMapped={false} />
          </mesh>
          <mesh position={[0.9, 0, 0]} rotation={[0, Math.PI / 2, 0]}>
            <coneGeometry args={[0.25, 0.4, 8]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <mesh position={[-0.9, 0, 0]} rotation={[0, -Math.PI / 2, 0]}>
            <coneGeometry args={[0.25, 0.4, 8]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <mesh position={[0, 0, 0]}>
            <boxGeometry args={[0.35, 0.35, 0.35]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.05} threshold={15} />
          </mesh>
          <Html center distanceFactor={8} style={{ fontSize: "10px", color: "#fff", fontWeight: "bold", fontFamily: "monospace", pointerEvents: "none" }}>
            NAT
          </Html>
          <GlowShell color={color} scale={1.3} />
        </group>
      );
    /* 12. DNS — tag/label shape with "DNS" text */
    case "dns":
      return (
        <group scale={scale}>
          <mesh position={[0.15, 0, 0]}>
            <boxGeometry args={[1.1, 0.55, 0.1]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.03} threshold={15} />
          </mesh>
          <mesh position={[-0.55, 0, 0]} rotation={[0, 0, Math.PI / 2]}>
            <coneGeometry args={[0.28, 0.35, 3]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.0} transparent opacity={0.9} toneMapped={false} />
          </mesh>
          <mesh position={[-0.4, 0, 0.06]} rotation={[-Math.PI / 2, 0, 0]}>
            <torusGeometry args={[0.07, 0.02, 6, 16]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <Html center distanceFactor={8} style={{ fontSize: "14px", color: "#fff", fontWeight: "bold", fontFamily: "monospace", pointerEvents: "none", marginLeft: "10px" }}>
            DNS
          </Html>
          <GlowShell color={color} scale={1.2} />
        </group>
      );
    /* 13. API Gateway — arch/gate with API entrance */
    case "apigateway":
      return (
        <group scale={scale}>
          <mesh position={[-0.7, -0.1, 0]}>
            <boxGeometry args={[0.2, 1.4, 0.2]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.02} threshold={15} />
          </mesh>
          <mesh position={[0.7, -0.1, 0]}>
            <boxGeometry args={[0.2, 1.4, 0.2]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.02} threshold={15} />
          </mesh>
          <mesh position={[0, 0.65, 0]}>
            <boxGeometry args={[1.6, 0.25, 0.2]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.02} threshold={15} />
          </mesh>
          <mesh position={[0, 0.55, 0]} rotation={[0, 0, 0]}>
            <torusGeometry args={[0.55, 0.08, 8, 16, Math.PI]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <Html center distanceFactor={8} style={{ fontSize: "14px", color: "#fff", fontWeight: "bold", fontFamily: "monospace", pointerEvents: "none" }}>
            API
          </Html>
          <GlowShell color={color} scale={1.4} />
        </group>
      );
    /* 14. MQ — envelopes lined up in queue with flow arrows */
    case "mq":
      return (
        <group scale={scale}>
          {[-0.6, 0, 0.6].map((x, i) => (
            <group key={i} position={[x, 0, 0]}>
              <mesh>
                <boxGeometry args={[0.4, 0.3, 0.25]} />
                <TechMaterial color={color} hovered={hovered} />
                <Edges color={edgeColor} scale={1.02} threshold={15} />
              </mesh>
              <mesh position={[0, 0.16, 0]} rotation={[Math.PI / 4, 0, 0]}>
                <boxGeometry args={[0.38, 0.02, 0.22]} />
                <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} transparent opacity={0.7} toneMapped={false} />
              </mesh>
            </group>
          ))}
          {[-0.3, 0.3].map((x, i) => (
            <mesh key={i} position={[x, 0, 0]} rotation={[0, Math.PI / 2, 0]}>
              <coneGeometry args={[0.08, 0.15, 6]} />
              <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.0} toneMapped={false} />
            </mesh>
          ))}
          <GlowShell color={color} scale={1.3} />
        </group>
      );
    /* 15. Cache — lightning bolt shape */
    case "cache":
      return (
        <group scale={scale}>
          <mesh position={[0.1, 0.5, 0]} rotation={[0, 0, -Math.PI / 8]}>
            <boxGeometry args={[0.15, 0.5, 0.1]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.5} toneMapped={false} />
          </mesh>
          <mesh position={[-0.1, 0.1, 0]} rotation={[0, 0, Math.PI / 8]}>
            <boxGeometry args={[0.15, 0.4, 0.1]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.5} toneMapped={false} />
          </mesh>
          <mesh position={[0.1, -0.3, 0]} rotation={[0, 0, -Math.PI / 8]}>
            <boxGeometry args={[0.15, 0.45, 0.1]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.5} toneMapped={false} />
          </mesh>
          <mesh position={[0.2, 0.8, 0]}>
            <coneGeometry args={[0.1, 0.2, 4]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={3.0} toneMapped={false} />
          </mesh>
          <mesh position={[0.15, -0.65, 0]} rotation={[0, 0, Math.PI]}>
            <coneGeometry args={[0.1, 0.2, 4]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={3.0} toneMapped={false} />
          </mesh>
          <GlowShell color={color} scale={1.2} />
        </group>
      );
    /* 16. Container — shipping container with crane on top */
    case "container":
      return (
        <group scale={scale}>
          <RoundedBox args={[1.4, 0.6, 0.6]} radius={0.04} smoothness={4} position={[0, -0.3, 0]}>
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.02} threshold={15} />
          </RoundedBox>
          {[-0.5, -0.25, 0, 0.25, 0.5].map((x) => (
            <GlowStrip key={x} color={color} position={[x, -0.3, 0.31]} args={[0.02, 0.5, 0.02]} />
          ))}
          <mesh position={[-0.5, 0.2, 0]}>
            <boxGeometry args={[0.08, 0.6, 0.08]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <mesh position={[0.5, 0.2, 0]}>
            <boxGeometry args={[0.08, 0.6, 0.08]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <mesh position={[0, 0.5, 0]}>
            <boxGeometry args={[1.2, 0.06, 0.06]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <mesh position={[0, 0.35, 0]}>
            <cylinderGeometry args={[0.01, 0.01, 0.3, 4]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.0} toneMapped={false} />
          </mesh>
          <mesh position={[0, 0.2, 0]}>
            <torusGeometry args={[0.06, 0.02, 6, 12]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.0} toneMapped={false} />
          </mesh>
          <GlowShell color={color} scale={1.4} />
        </group>
      );
    /* 17. Serverless — ƒ function symbol with cloud outline */
    case "serverless":
      return (
        <group scale={scale}>
          <mesh position={[-0.35, 0, 0]}>
            <sphereGeometry args={[0.5, 12, 12]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.3} transparent opacity={0.1} wireframe />
          </mesh>
          <mesh position={[0.35, 0, 0]}>
            <sphereGeometry args={[0.5, 12, 12]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.3} transparent opacity={0.1} wireframe />
          </mesh>
          <mesh position={[0, 0.25, 0]}>
            <sphereGeometry args={[0.55, 12, 12]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.3} transparent opacity={0.1} wireframe />
          </mesh>
          <mesh position={[0, -0.15, 0]}>
            <sphereGeometry args={[0.6, 12, 12]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.3} transparent opacity={0.1} wireframe />
          </mesh>
          <Html center distanceFactor={8} style={{ fontSize: "28px", color: color, fontWeight: "bold", fontFamily: "serif", fontStyle: "italic", pointerEvents: "none" }}>
            ƒ
          </Html>
          <GlowShell color={color} scale={1.4} />
        </group>
      );
    /* 18. Auto Scaling — two circular arrows forming a ring */
    case "autoscaling":
      return (
        <group scale={scale}>
          <mesh rotation={[-Math.PI / 2, 0, 0]}>
            <torusGeometry args={[0.7, 0.08, 8, 32]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.02} threshold={15} />
          </mesh>
          <mesh position={[0.7, 0, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <coneGeometry args={[0.15, 0.3, 8]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.0} toneMapped={false} />
          </mesh>
          <mesh position={[-0.7, 0, 0]} rotation={[Math.PI / 2, 0, 0]}>
            <coneGeometry args={[0.15, 0.3, 8]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.0} toneMapped={false} />
          </mesh>
          <mesh position={[0, 0, 0.7]} rotation={[0, 0, 0]}>
            <coneGeometry args={[0.12, 0.25, 8]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.8} toneMapped={false} />
          </mesh>
          <mesh position={[0, 0, -0.7]} rotation={[Math.PI, 0, 0]}>
            <coneGeometry args={[0.12, 0.25, 8]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.8} toneMapped={false} />
          </mesh>
          <GlowShell color={color} scale={1.2} />
        </group>
      );
    /* 19. Monitor — dashboard gauge with needle and scale marks */
    case "monitor":
      return (
        <group scale={scale}>
          <mesh rotation={[-Math.PI / 2, 0, 0]}>
            <torusGeometry args={[0.7, 0.06, 8, 16, Math.PI]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <mesh position={[0, 0, 0]} rotation={[0, 0, -Math.PI / 4]}>
            <boxGeometry args={[0.55, 0.04, 0.04]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.0} toneMapped={false} />
          </mesh>
          <mesh>
            <sphereGeometry args={[0.1, 12, 12]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.0} toneMapped={false} />
          </mesh>
          {[-Math.PI / 2, -Math.PI / 4, 0, Math.PI / 4].map((a, i) => (
            <mesh key={i} position={[Math.cos(a) * 0.7, 0, Math.sin(a) * 0.7]} rotation={[0, -a, 0]}>
              <boxGeometry args={[0.12, 0.03, 0.03]} />
              <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
            </mesh>
          ))}
          <mesh position={[0, -0.05, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <circleGeometry args={[0.65, 32, 0, Math.PI]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.2} transparent opacity={0.15} side={THREE.DoubleSide} />
          </mesh>
          <GlowShell color={color} scale={1.2} />
        </group>
      );
    /* 20. IAM — key shape with clear teeth */
    case "iam":
      return (
        <group scale={scale}>
          <mesh position={[-0.4, 0.2, 0]} rotation={[Math.PI / 2, 0, 0]}>
            <torusGeometry args={[0.3, 0.08, 8, 24]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.03} threshold={15} />
          </mesh>
          <mesh position={[0.1, 0.2, 0]}>
            <boxGeometry args={[0.7, 0.08, 0.08]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <mesh position={[0.35, 0.1, 0]}>
            <boxGeometry args={[0.08, 0.2, 0.08]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <mesh position={[0.55, 0.1, 0]}>
            <boxGeometry args={[0.08, 0.15, 0.08]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <mesh position={[0.7, 0.12, 0]}>
            <boxGeometry args={[0.06, 0.1, 0.06]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <mesh position={[-0.4, 0.2, 0]}>
            <cylinderGeometry args={[0.15, 0.15, 0.06, 16]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.8} transparent opacity={0.5} toneMapped={false} />
          </mesh>
          <GlowShell color={color} scale={1.2} />
        </group>
      );
    /* 21. KMS — padlock with key in the keyhole */
    case "kms":
      return (
        <group scale={scale}>
          <mesh position={[0, 0.25, 0]} rotation={[0, 0, Math.PI / 2]}>
            <torusGeometry args={[0.3, 0.06, 8, 16, Math.PI]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <mesh position={[0, -0.2, 0]}>
            <boxGeometry args={[0.7, 0.6, 0.3]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.03} threshold={15} />
          </mesh>
          <mesh position={[0, -0.2, 0.16]}>
            <cylinderGeometry args={[0.08, 0.08, 0.06, 6]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.0} toneMapped={false} />
          </mesh>
          <mesh position={[0, -0.35, 0.16]}>
            <boxGeometry args={[0.04, 0.2, 0.04]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.5} toneMapped={false} />
          </mesh>
          <mesh position={[0, -0.42, 0.16]}>
            <boxGeometry args={[0.1, 0.04, 0.04]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.5} toneMapped={false} />
          </mesh>
          <GlowShell color={color} scale={1.2} />
        </group>
      );
    /* 22. VPN — tunnel shape with entrance and exit */
    case "vpn":
      return (
        <group scale={scale}>
          <mesh rotation={[0, 0, Math.PI / 2]}>
            <cylinderGeometry args={[0.6, 0.6, 1.6, 16, 1, true]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.4} transparent opacity={0.3} side={THREE.DoubleSide} metalness={0.8} roughness={0.2} />
          </mesh>
          <mesh position={[-0.8, 0, 0]} rotation={[0, 0, Math.PI / 2]}>
            <torusGeometry args={[0.6, 0.04, 8, 24]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.0} toneMapped={false} />
          </mesh>
          <mesh position={[0.8, 0, 0]} rotation={[0, 0, Math.PI / 2]}>
            <torusGeometry args={[0.6, 0.04, 8, 24]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.0} toneMapped={false} />
          </mesh>
          <mesh position={[0, 0, 0]} rotation={[0, 0, Math.PI / 2]}>
            <torusGeometry args={[0.6, 0.02, 8, 24]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} transparent opacity={0.6} toneMapped={false} />
          </mesh>
          <mesh position={[-0.5, 0, 0]}>
            <sphereGeometry args={[0.08, 8, 8]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.5} toneMapped={false} />
          </mesh>
          <mesh position={[0.5, 0, 0]}>
            <sphereGeometry args={[0.08, 8, 8]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.5} toneMapped={false} />
          </mesh>
          <GlowShell color={color} scale={1.3} />
        </group>
      );
    /* 23. AI/ML — brain shape with neural connections inside */
    case "ai":
      return (
        <group scale={scale}>
          <mesh position={[-0.3, 0, 0]}>
            <sphereGeometry args={[0.6, 16, 16]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.03} threshold={15} />
          </mesh>
          <mesh position={[0.3, 0, 0]}>
            <sphereGeometry args={[0.6, 16, 16]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.03} threshold={15} />
          </mesh>
          {[[0, 0.4, 0.4], [0, -0.4, 0.4], [0, 0.4, -0.4], [0, -0.4, -0.4], [0, 0.5, 0], [0, -0.5, 0], [0, 0, 0.5], [0, 0, -0.5]].map((p, i) => (
            <mesh key={i} position={p as [number, number, number]}>
              <sphereGeometry args={[0.08, 8, 8]} />
              <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.5} toneMapped={false} />
            </mesh>
          ))}
          {[
            [[-0.3, 0, 0], [0, 0.4, 0.4]],
            [[0.3, 0, 0], [0, 0.4, 0.4]],
            [[-0.3, 0, 0], [0, -0.4, -0.4]],
            [[0.3, 0, 0], [0, -0.4, -0.4]],
            [[0, 0.5, 0], [0, -0.5, 0]],
            [[0, 0, 0.5], [0, 0, -0.5]],
          ].map((line, i) => (
            <Line key={i} points={line as [number, number, number][]} color={color} lineWidth={1} transparent opacity={0.5} />
          ))}
          <GlowShell color={color} scale={1.4} />
        </group>
      );
    /* 24. Big Data — warehouse shape with data stacks inside */
    case "bigdata":
      return (
        <group scale={scale}>
          <mesh position={[0, -0.2, 0]}>
            <boxGeometry args={[1.3, 0.9, 1.0]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.02} threshold={15} />
          </mesh>
          <mesh position={[0, 0.45, 0]} rotation={[0, Math.PI / 4, 0]}>
            <coneGeometry args={[1.0, 0.5, 4]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.03} threshold={15} />
          </mesh>
          {[-0.3, 0, 0.3].map((x) =>
            [-0.15, 0.15].map((z) => (
              <mesh key={`${x}-${z}`} position={[x, -0.35, z]}>
                <boxGeometry args={[0.2, 0.4, 0.2]} />
                <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} transparent opacity={0.7} toneMapped={false} />
                <Edges color={edgeColor} scale={1.05} threshold={15} />
              </mesh>
            ))
          )}
          <GlowStrip color={color} position={[0, -0.2, 0.51]} args={[0.4, 0.5, 0.02]} />
          <GlowStrip color={color} position={[-0.4, -0.2, 0.51]} args={[0.02, 0.5, 0.02]} />
          <GlowStrip color={color} position={[0.4, -0.2, 0.51]} args={[0.02, 0.5, 0.02]} />
          <GlowShell color={color} scale={1.4} />
        </group>
      );
    /* 25. Stream — wave shape flowing left to right */
    case "stream":
      return (
        <group scale={scale}>
          {[-0.7, -0.35, 0, 0.35, 0.7].map((x, i) => (
            <mesh key={i} position={[x, Math.sin(i * 1.2) * 0.4, 0]} rotation={[0, 0, Math.PI / 2]}>
              <torusGeometry args={[0.18, 0.06, 6, 12]} />
              <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} transparent opacity={0.8} toneMapped={false} />
            </mesh>
          ))}
          {[-0.7, -0.35, 0, 0.35, 0.7].map((x, i) => (
            <mesh key={`s${i}`} position={[x, Math.sin(i * 1.2) * 0.4, 0]}>
              <sphereGeometry args={[0.08, 8, 8]} />
              <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.5} toneMapped={false} />
            </mesh>
          ))}
          <mesh position={[0.95, 0, 0]} rotation={[0, Math.PI / 2, 0]}>
            <coneGeometry args={[0.12, 0.25, 6]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.0} toneMapped={false} />
          </mesh>
          <GlowShell color={color} scale={1.2} />
        </group>
      );
    /* EIP — wireframe globe with location pin */
    case "eip":
      return (
        <group scale={scale}>
          <mesh>
            <sphereGeometry args={[0.65, 12, 12]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.4} transparent opacity={0.15} wireframe />
          </mesh>
          <mesh>
            <sphereGeometry args={[0.65, 16, 16]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.1} transparent opacity={0.05} metalness={0.9} roughness={0.1} />
          </mesh>
          <mesh position={[0, 0.95, 0]}>
            <coneGeometry args={[0.12, 0.35, 8]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.5} toneMapped={false} />
          </mesh>
          <GlowShell color={color} scale={1.2} />
        </group>
      );
    default:
      return (
        <group scale={scale}>
          <mesh>
            <cylinderGeometry args={[0.9, 0.9, 1.2, 6]} />
            <TechMaterial color={color} hovered={hovered} />
            <Edges color={edgeColor} scale={1.03} threshold={15} />
          </mesh>
          <TechRing color={color} radius={0.75} y={0.75} />
          <GlowShell color={color} scale={1.4} />
        </group>
      );
  }
}

/* ---------- Node label (glassmorphism) ---------- */

function NodeLabel({ name, type, position, color, hovered }: { name: string; type: string; position: [number, number, number]; color: string; hovered: boolean }) {
  return (
    <Html position={[position[0], position[1] - 1.6, position[2]]} center distanceFactor={14} occlude>
      <div style={{
        background: hovered ? `linear-gradient(135deg, ${color}dd, ${color}88)` : "rgba(15, 15, 35, 0.7)",
        backdropFilter: "blur(8px)",
        WebkitBackdropFilter: "blur(8px)",
        color: "#fff",
        padding: "4px 10px",
        borderRadius: "6px",
        fontSize: "11px",
        fontWeight: 600,
        fontFamily: "'Segoe UI', system-ui, sans-serif",
        whiteSpace: "nowrap",
        border: `1px solid ${hovered ? color : color + "44"}`,
        boxShadow: hovered ? `0 0 16px ${color}88, 0 2px 8px rgba(0,0,0,0.4)` : `0 0 6px ${color}33, 0 1px 4px rgba(0,0,0,0.3)`,
        pointerEvents: "none",
        transition: "all 0.2s ease",
        letterSpacing: "0.3px",
      }}>
        {name}
        <span style={{ opacity: 0.5, marginLeft: "5px", fontSize: "9px", fontFamily: "monospace" }}>{type}</span>
      </div>
    </Html>
  );
}

/* ---------- Scene node ---------- */

function SceneNode({ node, onSelect, selected, deployDelay }: { node: PositionedNode; onSelect: (n: GraphNode) => void; selected: boolean; deployDelay?: number }) {
  const [hovered, setHovered] = useState(false);
  const meshRef = useRef<THREE.Group>(null);
  const [deployY, setDeployY] = useState(deployDelay !== undefined ? -10 : 0);
  const animStart = useRef<number>(0);

  useFrame((state) => {
    if (meshRef.current && hovered) {
      meshRef.current.rotation.y += 0.008;
    }
    if (deployDelay !== undefined && meshRef.current) {
      const t = state.clock.elapsedTime;
      if (t >= deployDelay) {
        if (animStart.current === 0) animStart.current = t;
        const progress = Math.min((t - animStart.current) / 1.0, 1);
        const eased = 1 - Math.pow(1 - progress, 3);
        setDeployY(-10 + eased * (node.position[1] + 10));
      }
    }
  });

  const currentPos: [number, number, number] = deployDelay !== undefined
    ? [node.position[0], deployY, node.position[2]]
    : node.position;
  const isDeployed = deployDelay === undefined || deployY > -8;

  return (
    <Float speed={hovered ? 0 : 1.5} rotationIntensity={0.3} floatIntensity={0.4}>
      <group
        ref={meshRef}
        position={currentPos}
        visible={isDeployed}
        onClick={(e) => { e.stopPropagation(); onSelect(node); }}
        onPointerOver={(e) => { e.stopPropagation(); setHovered(true); document.body.style.cursor = "pointer"; }}
        onPointerOut={() => { setHovered(false); document.body.style.cursor = "default"; }}
      >
        <NodeShape category={node.category} color={node.color} hovered={hovered || selected} />
        <NodeLabel name={node.name} type={node.type} position={currentPos} color={node.color} hovered={hovered || selected} />
      </group>
    </Float>
  );
}

/* ---------- Edge / Connection ---------- */

function SceneEdge({ from, to, color, animate, visible }: { from: [number, number, number]; to: [number, number, number]; color: string; animate: boolean; visible?: boolean }) {
  const showLine = visible === undefined || visible;
  const points = useMemo(() => {
    const mid: [number, number, number] = [
      (from[0] + to[0]) / 2,
      (from[1] + to[1]) / 2 + 0.5,
      (from[2] + to[2]) / 2,
    ];
    return [new THREE.Vector3(...from), new THREE.Vector3(...mid), new THREE.Vector3(...to)];
  }, [from, to]);

  const curve = useMemo(() => new THREE.CatmullRomCurve3(points), [points]);

  const particleRef = useRef<THREE.Mesh>(null);
  const particleRef2 = useRef<THREE.Mesh>(null);
  useFrame((state) => {
    if (animate && showLine) {
      const t1 = (state.clock.elapsedTime * 0.25) % 1;
      const t2 = (state.clock.elapsedTime * 0.25 + 0.5) % 1;
      if (particleRef.current) particleRef.current.position.copy(curve.getPoint(t1));
      if (particleRef2.current) particleRef2.current.position.copy(curve.getPoint(t2));
    }
  });

  if (!showLine) return null;

  return (
    <>
      <Line points={points} color={color} lineWidth={2} transparent opacity={0.4} />
      {animate && (
        <>
          <mesh ref={particleRef}>
            <sphereGeometry args={[0.1, 12, 12]} />
            <meshBasicMaterial color={color} transparent opacity={0.9} />
          </mesh>
          <mesh ref={particleRef2}>
            <sphereGeometry args={[0.08, 12, 12]} />
            <meshBasicMaterial color={color} transparent opacity={0.6} />
          </mesh>
        </>
      )}
    </>
  );
}

/* ---------- Grid Floor ---------- */

function GridFloor() {
  return (
    <group position={[0, -5, 0]}>
      <gridHelper args={[40, 40, "#7C3AED", "#1a1a3e"]} />
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.01, 0]}>
        <planeGeometry args={[40, 40]} />
        <meshBasicMaterial color="#0a0a1a" transparent opacity={0.5} />
      </mesh>
    </group>
  );
}

/* ---------- Main 3D Scene ---------- */

function Scene({ data, provider, selectedNode, onSelectNode, deployMode }: {
  data: GraphData;
  provider: string;
  selectedNode: string | null;
  onSelectNode: (n: GraphNode) => void;
  deployMode?: boolean;
}) {
  const colors = getColors(provider);
  const positionedNodes = useMemo(() => layoutNodes(data.nodes, data.edges, colors), [data.nodes, data.edges, colors]);
  const nodeMap = useMemo(() => {
    const m = new Map<string, PositionedNode>();
    positionedNodes.forEach((n) => m.set(n.id, n));
    return m;
  }, [positionedNodes]);

  const nodeDelays = useMemo(() => {
    if (!deployMode) return new Map<string, number>();
    const m = new Map<string, number>();
    positionedNodes.forEach((n, i) => m.set(n.id, i * 0.4));
    return m;
  }, [deployMode, positionedNodes]);

  const [deployedCount, setDeployedCount] = useState(0);
  useFrame((state) => {
    if (!deployMode) return;
    const t = state.clock.elapsedTime;
    const count = positionedNodes.filter((n) => {
      const delay = nodeDelays.get(n.id) ?? 0;
      return t >= delay + 1.0;
    }).length;
    if (count !== deployedCount) setDeployedCount(count);
  });

  return (
    <>
      {/* Lighting */}
      <ambientLight intensity={0.3} color="#7C3AED" />
      <pointLight position={[10, 15, 10]} intensity={1.5} color="#9C27B0" distance={50} />
      <pointLight position={[-10, 5, -10]} intensity={1.0} color="#3F51B5" distance={40} />
      <pointLight position={[0, -5, 0]} intensity={0.5} color="#1A237E" distance={30} />
      <directionalLight position={[5, 10, 5]} intensity={0.4} color="#E1BEE7" />

      {/* Background stars */}
      <Stars radius={50} depth={20} count={800} factor={3} saturation={0.5} fade speed={0.5} />

      {/* Grid floor */}
      <GridFloor />

      {/* Nodes */}
      {positionedNodes.map((node) => (
        <SceneNode
          key={node.id}
          node={node}
          onSelect={onSelectNode}
          selected={selectedNode === node.id}
          deployDelay={deployMode ? nodeDelays.get(node.id) : undefined}
        />
      ))}

      {/* Edges */}
      {data.edges.map((edge, i) => {
        const from = nodeMap.get(edge.from);
        const to = nodeMap.get(edge.to);
        if (!from || !to) return null;
        const fromDeployed = !deployMode || (nodeDelays.get(edge.from) ?? 0) + 1.0 <= (deployedCount > 0 ? 999 : 0);
        const toDeployed = !deployMode || (nodeDelays.get(edge.to) ?? 0) + 1.0 <= (deployedCount > 0 ? 999 : 0);
        return (
          <SceneEdge
            key={i}
            from={from.position}
            to={to.position}
            color={colors.connection}
            animate={true}
            visible={!deployMode || (fromDeployed && toDeployed)}
          />
        );
      })}

      <OrbitControls enablePan enableZoom enableRotate minDistance={4} maxDistance={35} autoRotate={!deployMode} autoRotateSpeed={0.3} />
    </>
  );
}

/* ---------- Public component ---------- */

export interface Infrastructure3DProps {
  data: GraphData;
  provider: string;
  fullscreen?: boolean;
  deployMode?: boolean;
  onNodeSelect?: (node: GraphNode) => void;
}

export function Infrastructure3D({ data, provider, fullscreen, deployMode, onNodeSelect }: Infrastructure3DProps) {
  const [selectedNode, setSelectedNode] = useState<string | null>(null);
  const [selectedDetail, setSelectedDetail] = useState<GraphNode | null>(null);

  const handleSelect = (node: GraphNode) => {
    setSelectedNode(node.id);
    setSelectedDetail(node);
    onNodeSelect?.(node);
  };

  if (data.nodes.length === 0) {
    return (
      <div className="infra3d-empty">
        <svg viewBox="0 0 64 64" width="48" height="48" fill="none" xmlns="http://www.w3.org/2000/svg">
          <circle cx="32" cy="32" r="20" stroke="#7C3AED" strokeWidth="2" strokeDasharray="4 4" opacity="0.5" />
          <path d="M22 32h20M32 22v20" stroke="#7C3AED" strokeWidth="2" strokeLinecap="round" opacity="0.5" />
        </svg>
        <p className="muted">No resources to visualize. Deploy a project first.</p>
      </div>
    );
  }

  return (
    <div className={"infra3d-container" + (fullscreen ? " fullscreen" : "")}>
      <Canvas
        camera={{ position: [12, 10, 12], fov: 50 }}
        dpr={[1, 2]}
        gl={{ antialias: true, alpha: true }}
      >
        <Suspense fallback={null}>
          <Scene
            data={data}
            provider={provider}
            selectedNode={selectedNode}
            onSelectNode={handleSelect}
            deployMode={deployMode}
          />
        </Suspense>
      </Canvas>

      {/* Legend */}
      <div className="infra3d-legend">
        <div className="legend-title">{provider}</div>
        <div className="legend-items">
          {Array.from(new Set(data.nodes.map((n) => n.category))).map((cat) => {
            const colors = getColors(provider);
            const c = colorForCategory(cat, colors);
            return (
              <div key={cat} className="legend-item">
                <span className="legend-dot" style={{ background: c, boxShadow: `0 0 6px ${c}` }} />
                <span className="legend-label">{cat}</span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Node detail card */}
      {selectedDetail && (
        <div className="infra3d-detail-card">
          <div className="detail-card-header">
            <strong>{selectedDetail.name}</strong>
            <button className="detail-close-btn" onClick={() => { setSelectedDetail(null); setSelectedNode(null); }}>x</button>
          </div>
          <div className="detail-card-body">
            <div className="detail-row"><span className="detail-key">Type</span><span className="detail-val">{selectedDetail.type}</span></div>
            <div className="detail-row"><span className="detail-key">Category</span><span className="detail-val">{selectedDetail.category}</span></div>
            <div className="detail-row"><span className="detail-key">Provider</span><span className="detail-val">{selectedDetail.provider}</span></div>
            {selectedDetail.attributes && Object.entries(selectedDetail.attributes).slice(0, 8).map(([k, v]) => (
              <div key={k} className="detail-row"><span className="detail-key">{k}</span><span className="detail-val">{String(v)}</span></div>
            ))}
          </div>
        </div>
      )}

      {/* Controls hint */}
      <div className="infra3d-hint">Drag to rotate - Scroll to zoom - Click node for details</div>
    </div>
  );
}

/* ---------- Graph builder from manage resources ---------- */

export function buildGraphFromResources(
  resources: Record<string, unknown>[],
  provider: string,
): GraphData {
  const nodes: GraphNode[] = [];
  const edges: GraphEdge[] = [];

  for (const r of resources) {
    const type = (r.type as string) || "unknown";
    const name = (r.name as string) || "unnamed";
    const id = `${type}.${name}`;
    const category = detectCategory(type);
    nodes.push({ id, type, name, category, provider, attributes: r as Record<string, unknown> });
  }

  const vpcNodes = nodes.filter((n) => n.category === "vpc");
  const subnetNodes = nodes.filter((n) => n.category === "subnet");
  const sgNodes = nodes.filter((n) => n.category === "security");
  const computeNodes = nodes.filter((n) => n.category === "compute");
  const dbNodes = nodes.filter((n) => n.category === "database");
  const lbNodes = nodes.filter((n) => n.category === "loadbalancer");
  const apiGwNodes = nodes.filter((n) => n.category === "apigateway");
  const eipNodes = nodes.filter((n) => n.category === "eip");
  const natNodes = nodes.filter((n) => n.category === "nat");
  const cdnNodes = nodes.filter((n) => n.category === "cdn");
  const dnsNodes = nodes.filter((n) => n.category === "dns");
  const routeNodes = nodes.filter((n) => n.category === "routetable");
  const storageNodes = nodes.filter((n) => n.category === "storage" || n.category === "blockstorage");
  const containerNodes = nodes.filter((n) => n.category === "container");
  const cacheNodes = nodes.filter((n) => n.category === "cache");
  const mqNodes = nodes.filter((n) => n.category === "mq");
  const vpnNodes = nodes.filter((n) => n.category === "vpn");
  const monitorNodes = nodes.filter((n) => n.category === "monitor");
  const aiNodes = nodes.filter((n) => n.category === "ai");
  const bigdataNodes = nodes.filter((n) => n.category === "bigdata");
  const streamNodes = nodes.filter((n) => n.category === "stream");

  for (const s of subnetNodes) { if (vpcNodes.length > 0) edges.push({ from: s.id, to: vpcNodes[0].id }); }
  for (const sg of sgNodes) { if (vpcNodes.length > 0) edges.push({ from: sg.id, to: vpcNodes[0].id }); }
  for (const c of computeNodes) {
    if (subnetNodes.length > 0) edges.push({ from: c.id, to: subnetNodes[0].id });
    if (sgNodes.length > 0) edges.push({ from: c.id, to: sgNodes[0].id });
  }
  for (const db of dbNodes) { if (subnetNodes.length > 0) edges.push({ from: db.id, to: subnetNodes[0].id }); }
  for (const lb of lbNodes) { if (computeNodes.length > 0) edges.push({ from: lb.id, to: computeNodes[0].id }); }
  for (const gw of apiGwNodes) { if (vpcNodes.length > 0) edges.push({ from: gw.id, to: vpcNodes[0].id }); }
  for (const eip of eipNodes) {
    if (computeNodes.length > 0) edges.push({ from: eip.id, to: computeNodes[0].id });
    else if (apiGwNodes.length > 0) edges.push({ from: eip.id, to: apiGwNodes[0].id });
  }
  for (const n of natNodes) { if (vpcNodes.length > 0) edges.push({ from: n.id, to: vpcNodes[0].id }); }
  for (const r of routeNodes) { if (vpcNodes.length > 0) edges.push({ from: r.id, to: vpcNodes[0].id }); }
  for (const d of dnsNodes) { if (vpcNodes.length > 0) edges.push({ from: d.id, to: vpcNodes[0].id }); }
  for (const c of cdnNodes) { if (computeNodes.length > 0) edges.push({ from: c.id, to: computeNodes[0].id }); }
  for (const s of storageNodes) { if (computeNodes.length > 0) edges.push({ from: s.id, to: computeNodes[0].id }); }
  for (const c of containerNodes) { if (computeNodes.length > 0) edges.push({ from: c.id, to: computeNodes[0].id }); }
  for (const c of cacheNodes) { if (computeNodes.length > 0) edges.push({ from: c.id, to: computeNodes[0].id }); }
  for (const m of mqNodes) { if (computeNodes.length > 0) edges.push({ from: m.id, to: computeNodes[0].id }); }
  for (const v of vpnNodes) { if (vpcNodes.length > 0) edges.push({ from: v.id, to: vpcNodes[0].id }); }
  for (const m of monitorNodes) { if (computeNodes.length > 0) edges.push({ from: m.id, to: computeNodes[0].id }); }
  for (const a of aiNodes) { if (computeNodes.length > 0) edges.push({ from: a.id, to: computeNodes[0].id }); }
  for (const b of bigdataNodes) { if (dbNodes.length > 0) edges.push({ from: b.id, to: dbNodes[0].id }); }
  for (const s of streamNodes) { if (mqNodes.length > 0) edges.push({ from: s.id, to: mqNodes[0].id }); }

  return { nodes, edges };
}
