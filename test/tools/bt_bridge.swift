// Bluetooth serial (RFCOMM) bridge for macOS: talks to the ESP32 directly with IOBluetooth,
// because the Mac's /dev/cu.VEO-Test port often passes no data. stdin -> ESP32, ESP32 -> stdout.
// Usage: bt_bridge <address like 28-56-2f-49-ca-a2> [channel]
import Foundation
import IOBluetooth

setvbuf(stdout, nil, _IONBF, 0)
func log(_ s: String) { FileHandle.standardError.write((s + "\n").data(using: .utf8)!) }

final class Bridge: NSObject, IOBluetoothRFCOMMChannelDelegate {
    var channel: IOBluetoothRFCOMMChannel?
    func rfcommChannelData(_ ch: IOBluetoothRFCOMMChannel!, data p: UnsafeMutableRawPointer!, length n: Int) {
        FileHandle.standardOutput.write(Data(bytes: p, count: n))
    }
    func rfcommChannelOpenComplete(_ ch: IOBluetoothRFCOMMChannel!, status: IOReturn) {
        log(status == kIOReturnSuccess ? "BRIDGE: connected" : "BRIDGE: open failed \(status)")
        if status != kIOReturnSuccess { exit(2) }
    }
    func rfcommChannelClosed(_ ch: IOBluetoothRFCOMMChannel!) { log("BRIDGE: closed"); exit(3) }
}

let args = CommandLine.arguments
guard args.count > 1, let dev = IOBluetoothDevice(addressString: args[1]) else { log("BRIDGE: bad address"); exit(1) }
let chID = BluetoothRFCOMMChannelID(args.count > 2 ? UInt8(args[2])! : 1)
let bridge = Bridge()
var ch: IOBluetoothRFCOMMChannel?
// Give up if connecting hangs (the caller then starts a fresh bridge).
DispatchQueue.global().asyncAfter(deadline: .now() + 40) { if ch == nil { log("BRIDGE: connect timed out"); exit(2) } }
var r = dev.openRFCOMMChannelSync(&ch, withChannelID: chID, delegate: bridge)
for _ in 0..<3 where r != kIOReturnSuccess || ch == nil {
    // A stale link makes every open fail: drop the Mac's connection to the board, then try again.
    dev.closeConnection(); Thread.sleep(forTimeInterval: 3)
    ch = nil; r = dev.openRFCOMMChannelSync(&ch, withChannelID: chID, delegate: bridge)
}
if r != kIOReturnSuccess || ch == nil { log("BRIDGE: cannot connect (\(r)). Is the board on and paired?"); exit(2) }
bridge.channel = ch
log("BRIDGE: connected")
Thread.detachNewThread {
    while true {
        let d = FileHandle.standardInput.availableData
        if d.isEmpty { exit(0) }
        var bytes = [UInt8](d)
        DispatchQueue.main.async { _ = bridge.channel?.writeSync(&bytes, length: UInt16(bytes.count)) }
    }
}
RunLoop.main.run()
