// AI生成
import { useState, useRef, useEffect } from "react";
import { Canvas } from "@react-three/fiber";
import { OrbitControls } from "@react-three/drei";
import { NodeShape, type ResourceCategory } from "./components/Infrastructure3D";

const SHAPES: { cat: ResourceCategory; label: string; color: string }[] = [
  { cat: "database", label: "1. Database (RDS/MySQL)", color: "#60A5FA" },
  { cat: "compute", label: "2. VM/EC2", color: "#3A3A3A" },
  { cat: "security", label: "3. Security Group", color: "#FFB74D" },
  { cat: "storage", label: "4. Object Storage (S3/OSS)", color: "#3F8624" },
  { cat: "blockstorage", label: "5. Block Storage (EBS)", color: "#8B5CF6" },
  { cat: "loadbalancer", label: "6. Load Balancer", color: "#06B6D4" },
  { cat: "cdn", label: "7. CDN", color: "#14B8A6" },
  { cat: "vpc", label: "8. VPC", color: "#3B82F6" },
  { cat: "subnet", label: "9. Subnet", color: "#8B5CF6" },
  { cat: "routetable", label: "10. Route Table", color: "#F97316" },
  { cat: "nat", label: "11. NAT Gateway", color: "#EC4899" },
  { cat: "dns", label: "12. DNS", color: "#84CC16" },
  { cat: "apigateway", label: "13. API Gateway", color: "#A855F7" },
  { cat: "mq", label: "14. Message Queue", color: "#F59E0B" },
  { cat: "cache", label: "15. Cache (Redis)", color: "#EAB308" },
  { cat: "container", label: "16. Container (K8s)", color: "#3B82F6" },
  { cat: "serverless", label: "17. Serverless", color: "#10B981" },
  { cat: "autoscaling", label: "18. Auto Scaling", color: "#06B6D4" },
  { cat: "monitor", label: "19. Monitor/Log", color: "#F97316" },
  { cat: "iam", label: "20. IAM", color: "#EF4444" },
  { cat: "kms", label: "21. KMS", color: "#DC2626" },
  { cat: "vpn", label: "22. VPN", color: "#2563EB" },
  { cat: "ai", label: "23. AI/ML", color: "#7C3AED" },
  { cat: "bigdata", label: "24. Big Data", color: "#0891B2" },
  { cat: "stream", label: "25. Stream", color: "#0EA5E9" },
];

/** Lazy 3D card: only mounts Canvas when scrolled into view */
function LazyShapeCard({ cat, label, color }: { cat: ResourceCategory; label: string; color: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const obs = new IntersectionObserver(
      ([entry]) => setVisible(entry.isIntersecting),
      { rootMargin: "100px" }
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  return (
    <div ref={ref} style={{
      border: "1px solid #333",
      borderRadius: "8px",
      background: "#1a1a2e",
      overflow: "hidden",
    }}>
      <div style={{ height: "160px", position: "relative" }}>
        {visible ? (
          <Canvas camera={{ position: [3, 2, 3], fov: 50 }}>
            <ambientLight intensity={0.5} />
            <directionalLight position={[5, 5, 5]} intensity={1.0} />
            <pointLight position={[-3, 3, -3]} intensity={0.5} />
            <NodeShape category={cat} color={color} hovered={false} />
            <OrbitControls enableZoom={false} enablePan={false} autoRotate autoRotateSpeed={1.5} />
          </Canvas>
        ) : (
          <div style={{
            width: "100%", height: "100%",
            display: "flex", alignItems: "center", justifyContent: "center",
            color: "#444", fontSize: "13px",
          }}>
            Loading...
          </div>
        )}
      </div>
      <div style={{
        padding: "6px 8px",
        fontSize: "12px",
        color: "#aaa",
        background: "#0d0d1a",
        textAlign: "center",
      }}>
        {label}
      </div>
    </div>
  );
}

export default function ShapePreview() {
  const [idx, setIdx] = useState(0);
  const [mode, setMode] = useState<"single" | "all">("single");
  const cur = SHAPES[idx];

  return (
    <div style={{
      background: "#0a0a0f",
      minHeight: "100vh",
      padding: "16px",
      fontFamily: "system-ui, sans-serif",
      color: "#fff",
    }}>
      <div style={{ maxWidth: mode === "single" ? "700px" : "1100px", margin: "0 auto" }}>
        {/* Top bar */}
        <div style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: "12px",
        }}>
          {/* Mode toggle */}
          <div style={{ display: "flex", gap: "4px" }}>
            <button
              onClick={() => setMode("single")}
              style={{
                padding: "6px 14px",
                background: mode === "single" ? "#1a6dd8" : "#222",
                color: mode === "single" ? "#fff" : "#aaa",
                border: "1px solid #333",
                borderRadius: "6px",
                cursor: "pointer",
                fontSize: "13px",
              }}
            >
              Single
            </button>
            <button
              onClick={() => setMode("all")}
              style={{
                padding: "6px 14px",
                background: mode === "all" ? "#1a6dd8" : "#222",
                color: mode === "all" ? "#fff" : "#aaa",
                border: "1px solid #333",
                borderRadius: "6px",
                cursor: "pointer",
                fontSize: "13px",
              }}
            >
              All (Grid)
            </button>
          </div>

          {mode === "single" ? (
            <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
              <button
                onClick={() => setIdx((i) => Math.max(0, i - 1))}
                disabled={idx === 0}
                style={{
                  padding: "6px 14px",
                  background: idx === 0 ? "#333" : "#1a6dd8",
                  color: "#fff",
                  border: "none",
                  borderRadius: "6px",
                  cursor: idx === 0 ? "default" : "pointer",
                  fontSize: "13px",
                }}
              >
                {"\u2190 Prev"}
              </button>
              <h2 style={{ fontSize: "15px", margin: 0, minWidth: "200px", textAlign: "center" }}>
                {cur.label}
              </h2>
              <button
                onClick={() => setIdx((i) => Math.min(SHAPES.length - 1, i + 1))}
                disabled={idx === SHAPES.length - 1}
                style={{
                  padding: "6px 14px",
                  background: idx === SHAPES.length - 1 ? "#333" : "#1a6dd8",
                  color: "#fff",
                  border: "none",
                  borderRadius: "6px",
                  cursor: idx === SHAPES.length - 1 ? "default" : "pointer",
                  fontSize: "13px",
                }}
              >
                {"Next \u2192"}
              </button>
            </div>
          ) : (
            <h2 style={{ fontSize: "15px", margin: 0, color: "#aaa" }}>
              25 Shapes Overview
            </h2>
          )}
        </div>

        {/* Content area */}
        {mode === "single" ? (
          <>
            <div style={{
              width: "100%",
              height: "450px",
              border: "1px solid #333",
              borderRadius: "8px",
              overflow: "hidden",
              background: "#1a1a2e",
            }}>
              <Canvas camera={{ position: [3, 2, 3], fov: 50 }}>
                <ambientLight intensity={0.5} />
                <directionalLight position={[5, 5, 5]} intensity={1.0} />
                <pointLight position={[-3, 3, -3]} intensity={0.5} />
                <NodeShape category={cur.cat} color={cur.color} hovered={false} />
                <OrbitControls enablePan={false} autoRotate autoRotateSpeed={1.5} />
              </Canvas>
            </div>
            {/* Number selector */}
            <div style={{
              display: "flex",
              flexWrap: "wrap",
              gap: "4px",
              marginTop: "12px",
              justifyContent: "center",
            }}>
              {SHAPES.map((s, i) => (
                <button
                  key={s.cat}
                  onClick={() => setIdx(i)}
                  style={{
                    width: "32px",
                    height: "32px",
                    background: i === idx ? "#1a6dd8" : "#222",
                    color: i === idx ? "#fff" : "#aaa",
                    border: "1px solid #333",
                    borderRadius: "4px",
                    cursor: "pointer",
                    fontSize: "12px",
                    fontWeight: i === idx ? "bold" : "normal",
                  }}
                >
                  {i + 1}
                </button>
              ))}
            </div>
          </>
        ) : (
          /* All mode: 2D grid with lazy-loaded Canvas per card */
          <div style={{
            display: "grid",
            gridTemplateColumns: "repeat(5, 1fr)",
            gap: "10px",
          }}>
            {SHAPES.map((s) => (
              <LazyShapeCard key={s.cat} cat={s.cat} label={s.label} color={s.color} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
