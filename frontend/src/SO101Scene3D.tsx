import { useEffect, useRef } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'

interface SO101Scene3DProps {
  jointsDeg: number[]
  phase: string
}

export function SO101Scene3D({ jointsDeg, phase }: SO101Scene3DProps) {
  const mountRef = useRef<HTMLDivElement | null>(null)
  const targetJointsRef = useRef<number[]>(jointsDeg)
  const phaseRef = useRef<string>(phase)

  targetJointsRef.current = jointsDeg
  phaseRef.current = phase

  useEffect(() => {
    const container = mountRef.current
    if (!container) return

    const width = container.clientWidth || 520
    const height = 280

    const scene = new THREE.Scene()
    scene.background = new THREE.Color('#eaeae6')

    const camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 50)
    camera.position.set(2.3, 1.9, 2.5)

    const renderer = new THREE.WebGLRenderer({ antialias: true })
    renderer.setSize(width, height)
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    renderer.shadowMap.enabled = true
    container.appendChild(renderer.domElement)

    const controls = new OrbitControls(camera, renderer.domElement)
    controls.enableDamping = true
    controls.target.set(0.35, 0.45, 0)

    // Lighting
    const ambient = new THREE.AmbientLight('#ffffff', 0.85)
    scene.add(ambient)
    const dirLight = new THREE.DirectionalLight('#ffffff', 1.1)
    dirLight.position.set(3, 5, 3)
    dirLight.castShadow = true
    scene.add(dirLight)

    // Workbench grid
    const grid = new THREE.GridHelper(4, 16, '#b8b8b2', '#d6d6d0')
    scene.add(grid)

    const bench = new THREE.Mesh(
      new THREE.PlaneGeometry(4, 4),
      new THREE.MeshStandardMaterial({ color: '#e2e2dc', roughness: 0.95 }),
    )
    bench.rotation.x = -Math.PI / 2
    bench.position.y = -0.002
    bench.receiveShadow = true
    scene.add(bench)

    // Target Router + ESP32-S3 Jig
    const routerGroup = new THREE.Group()
    routerGroup.position.set(0.8, 0, 0)
    scene.add(routerGroup)

    const routerBody = new THREE.Mesh(
      new THREE.BoxGeometry(0.56, 0.1, 0.42),
      new THREE.MeshStandardMaterial({ color: '#1c1c1e', roughness: 0.5 }),
    )
    routerBody.position.y = 0.05
    routerBody.castShadow = true
    routerGroup.add(routerBody)

    const jigBoard = new THREE.Mesh(
      new THREE.BoxGeometry(0.18, 0.03, 0.14),
      new THREE.MeshStandardMaterial({ color: '#2b5946', roughness: 0.4 }),
    )
    jigBoard.position.set(-0.14, 0.115, 0.12)
    routerGroup.add(jigBoard)

    // Physical Reset Pin Button (depresses on ENGAGE_PIN)
    const resetPin = new THREE.Mesh(
      new THREE.CylinderGeometry(0.022, 0.022, 0.04, 16),
      new THREE.MeshStandardMaterial({ color: '#f59e0b', roughness: 0.3 }),
    )
    resetPin.position.set(-0.04, 0.115, 0.06)
    routerGroup.add(resetPin)

    // Physical Power Rocker Switch (toggles on POWER_CYCLE)
    const powerSwitch = new THREE.Mesh(
      new THREE.BoxGeometry(0.045, 0.035, 0.035),
      new THREE.MeshStandardMaterial({ color: '#dc2626', roughness: 0.4 }),
    )
    powerSwitch.position.set(0.06, 0.115, -0.09)
    routerGroup.add(powerSwitch)

    // Contact pulse ring
    const contactMat = new THREE.MeshBasicMaterial({
      color: '#f59e0b',
      transparent: true,
      opacity: 0.0,
      side: THREE.DoubleSide,
    })
    const contactRing = new THREE.Mesh(new THREE.RingGeometry(0.03, 0.065, 24), contactMat)
    contactRing.rotation.x = -Math.PI / 2
    contactRing.position.set(-0.04, 0.103, 0.06)
    routerGroup.add(contactRing)

    const ledMat = new THREE.MeshStandardMaterial({
      color: '#ef4444',
      emissive: '#ef4444',
      emissiveIntensity: 1.4,
    })
    const statusLed = new THREE.Mesh(new THREE.SphereGeometry(0.022, 12, 12), ledMat)
    statusLed.position.set(0.2, 0.105, 0.14)
    routerGroup.add(statusLed)

    // Articulated 6-DOF SO-101 Arm
    const darkMetal = new THREE.MeshStandardMaterial({ color: '#18181b', roughness: 0.35, metalness: 0.4 })
    const lightAlloy = new THREE.MeshStandardMaterial({ color: '#d4d4d0', roughness: 0.4, metalness: 0.2 })
    const accentMat = new THREE.MeshStandardMaterial({ color: '#d97706', roughness: 0.4 })

    const basePedestal = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.21, 0.1, 24), darkMetal)
    basePedestal.position.y = 0.05
    basePedestal.castShadow = true
    scene.add(basePedestal)

    // J1: Shoulder Pan
    const j1Pan = new THREE.Group()
    j1Pan.position.set(0, 0.1, 0)
    scene.add(j1Pan)

    const turret = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.14, 0.14, 20), lightAlloy)
    turret.position.y = 0.07
    turret.castShadow = true
    j1Pan.add(turret)

    // J2: Shoulder Lift
    const j2Lift = new THREE.Group()
    j2Lift.position.set(0, 0.14, 0)
    j1Pan.add(j2Lift)

    const upperArm = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.56, 0.09), darkMetal)
    upperArm.position.y = 0.28
    upperArm.castShadow = true
    j2Lift.add(upperArm)

    // J3: Elbow Flex
    const j3Elbow = new THREE.Group()
    j3Elbow.position.set(0, 0.56, 0)
    j2Lift.add(j3Elbow)

    const elbowJoint = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.11, 16), accentMat)
    elbowJoint.rotation.x = Math.PI / 2
    j3Elbow.add(elbowJoint)

    const forearm = new THREE.Mesh(new THREE.BoxGeometry(0.075, 0.48, 0.075), lightAlloy)
    forearm.position.y = 0.24
    forearm.castShadow = true
    j3Elbow.add(forearm)

    // J4: Wrist Flex
    const j4Wrist = new THREE.Group()
    j4Wrist.position.set(0, 0.48, 0)
    j3Elbow.add(j4Wrist)

    // J5: Wrist Roll
    const j5Roll = new THREE.Group()
    j4Wrist.add(j5Roll)

    const wristHub = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.08, 16), darkMetal)
    wristHub.position.y = 0.04
    j5Roll.add(wristHub)

    // J6: Gripper fingers
    const fingerL = new THREE.Mesh(new THREE.BoxGeometry(0.018, 0.12, 0.025), accentMat)
    const fingerR = new THREE.Mesh(new THREE.BoxGeometry(0.018, 0.12, 0.025), accentMat)
    fingerL.position.set(-0.035, 0.12, 0)
    fingerR.position.set(0.035, 0.12, 0)
    j5Roll.add(fingerL)
    j5Roll.add(fingerR)

    const currentJoints = [...targetJointsRef.current]
    let rafId = 0

    const animate = () => {
      rafId = requestAnimationFrame(animate)

      const target = targetJointsRef.current
      for (let i = 0; i < 6; i++) {
        currentJoints[i] += ((target[i] ?? 0) - currentJoints[i]) * 0.08
      }

      const deg2rad = Math.PI / 180
      j1Pan.rotation.y = (currentJoints[0] ?? 0) * deg2rad
      j2Lift.rotation.z = -(currentJoints[1] ?? -25) * deg2rad
      j3Elbow.rotation.z = -(currentJoints[2] ?? 45) * deg2rad
      j4Wrist.rotation.z = -(currentJoints[3] ?? -20) * deg2rad
      j5Roll.rotation.y = (currentJoints[4] ?? 0) * deg2rad

      const gripOffset = 0.015 + Math.max(0, Math.min(20, currentJoints[5] ?? 15)) * 0.002
      fingerL.position.x = -gripOffset
      fingerR.position.x = gripOffset

      const isEngaging = phaseRef.current === 'ENGAGE_PIN'
      const isPowerCycle = phaseRef.current === 'POWER_CYCLE'
      const isHealthy = phaseRef.current === 'VERIFY_LED' || phaseRef.current === 'RELEASE'

      // Animate reset button depression & power switch flip
      resetPin.position.y += ((isEngaging ? 0.098 : 0.115) - resetPin.position.y) * 0.2
      powerSwitch.rotation.z += ((isPowerCycle || isHealthy ? -0.45 : 0.35) - powerSwitch.rotation.z) * 0.2

      if (isEngaging || isPowerCycle) {
        contactRing.position.set(isEngaging ? -0.04 : 0.06, 0.103, isEngaging ? 0.06 : -0.09)
        contactMat.opacity = 0.55 + 0.35 * Math.sin(performance.now() * 0.012)
      } else {
        contactMat.opacity = 0
      }

      const ledColor = isHealthy ? '#22c55e' : isEngaging || isPowerCycle ? '#f59e0b' : '#ef4444'
      ledMat.color.set(ledColor)
      ledMat.emissive.set(ledColor)

      controls.update()
      renderer.render(scene, camera)
    }
    animate()

    const handleResize = () => {
      if (!container) return
      const w = container.clientWidth || 520
      camera.aspect = w / height
      camera.updateProjectionMatrix()
      renderer.setSize(w, height)
    }
    window.addEventListener('resize', handleResize)

    return () => {
      cancelAnimationFrame(rafId)
      window.removeEventListener('resize', handleResize)
      controls.dispose()
      renderer.dispose()
      if (renderer.domElement.parentNode === container) {
        container.removeChild(renderer.domElement)
      }
    }
  }, [])

  return (
    <div style={{ border: '1px solid var(--border-strong)', background: '#eaeae6', padding: 10, marginBottom: 10 }}>
      <div className="section-header" style={{ marginBottom: 6 }}>
        <span>SO-101 3D WORKBENCH // DRAG TO ORBIT</span>
        <span>{phase}</span>
      </div>
      <div ref={mountRef} style={{ width: '100%', height: 280, overflow: 'hidden', border: '1px solid var(--border)' }} />
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(6, 1fr)',
          gap: 4,
          fontFamily: 'var(--mono)',
          fontSize: 9,
          color: 'var(--ink-muted)',
          marginTop: 8,
        }}
      >
        {['J1 PAN', 'J2 LIFT', 'J3 ELB', 'J4 WRS', 'J5 ROL', 'J6 GRP'].map((lbl, idx) => (
          <div key={lbl} style={{ border: '1px solid var(--border)', background: 'var(--surface)', padding: '4px', textAlign: 'center' }}>
            <div>{lbl}</div>
            <div style={{ color: 'var(--ink)', fontWeight: 600 }}>{(jointsDeg[idx] ?? 0).toFixed(0)}°</div>
          </div>
        ))}
      </div>
    </div>
  )
}
