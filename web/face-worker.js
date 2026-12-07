/* CPU inference lives off the animation thread. All assets are served locally. */
let detector;
self.onmessage=async({data})=>{
  if(data.type==='init'){
    try{
      const {FilesetResolver,FaceDetector}=await import('/vendor/mediapipe/vision_bundle.mjs');
      const files=await FilesetResolver.forVisionTasks('/vendor/mediapipe/wasm');
      detector=await FaceDetector.createFromOptions(files,{baseOptions:{modelAssetPath:'/vendor/mediapipe/face.tflite',delegate:'CPU'},runningMode:'VIDEO',minDetectionConfidence:.6});
      postMessage({type:'ready'});
    }catch(error){postMessage({type:'error',message:error.message});}
    return;
  }
  if(data.type==='frame'){
    try{
      const result=detector.detectForVideo(data.frame,data.timestamp);
      postMessage({type:'faces',faces:result.detections.map(d=>d.boundingBox),width:data.frame.width,height:data.frame.height});
    }catch(error){postMessage({type:'error',message:error.message});}
    finally{data.frame.close();}
  }
};
