# Trace the top-center run in Dave's original JPEG, using native landscape pixels.
param([string]$Photo = "$PSScriptRoot\..\..\Dave-3MP.jpg",
      [string]$Output = "$PSScriptRoot\..\resources\DaveTop")
Add-Type -AssemblyName System.Drawing
$ErrorActionPreference='Stop'
$src=[Drawing.Bitmap]::FromFile((Resolve-Path $Photo))
if ($src.Width -ne 4000 -or $src.Height -ne 3000) {throw 'Expected the 4000 by 3000 raw JPEG.'}
$null=New-Item -Type Directory -Force -Path $Output
# All coordinates relative to the overview. Shared sides run north to south.
$sides=@(
'53 281 58 299 61 318 79 315 84 322 82 341 63 336 55 369',
'147 279 147 303 140 322 125 316 117 321 116 339 134 337 142 350 142 369',
'232 274 236 305 255 303 262 312 258 326 239 324 238 363',
'326 276 332 317 350 316 355 325 351 338 333 336 326 369',
'414 282 416 305 413 319 397 315 390 328 398 345 415 340 422 352 421 377',
'512 282 516 304 515 325 532 323 538 332 536 344 516 342 511 379',
'601 274 604 297 605 319 623 316 629 327 625 342 607 339 604 374',
'681 276 677 317 657 318 653 336 663 342 676 336 683 378')
$tops=@(
'53 281 69 276 93 276 89 253 100 249 111 254 108 271 131 274 147 279',
'147 279 179 278 176 260 185 254 196 260 195 277 218 274 232 274',
'232 274 259 273 275 268 270 249 280 243 291 247 289 264 309 268 326 276',
'326 276 362 279 359 259 369 254 380 259 378 277 398 281 414 282',
'414 282 436 281 454 287 452 305 465 311 480 306 474 287 493 283 512 282',
'512 282 533 278 546 278 545 297 558 301 572 294 566 277 580 274 601 274',
'601 274 635 272 630 252 643 246 652 251 650 269 681 276')
$bottoms=@(
'55 369 75 373 89 379 86 398 98 405 111 399 106 379 142 369',
'142 369 171 367 185 361 178 342 190 334 202 339 201 359 219 359 238 363',
'238 363 257 369 277 366 272 348 283 342 296 347 292 366 308 371 326 369',
'326 369 345 368 367 378 363 399 375 405 389 399 383 379 402 375 421 377',
'421 377 445 379 459 375 455 355 466 350 478 354 476 374 511 379',
'511 379 532 383 548 384 547 402 556 406 571 401 564 383 586 377 604 374',
'604 374 630 376 630 397 642 402 653 397 649 376 665 377 683 378')
function Get-SeamPoints([string]$coords) {
 $v=$coords.Split(' ')
 for($j=0;$j -lt $v.Length;$j+=2){[Drawing.PointF]::new([float]$v[$j],[float]$v[$j+1])}
}
$area=$src.Clone([Drawing.Rectangle]::new(1680,290,830,450),[Drawing.Imaging.PixelFormat]::Format24bppRgb)
$src.Dispose()
$board=[Drawing.Bitmap]::new(1245,975)
$bg=[Drawing.Graphics]::FromImage($board)
$bg.Clear([Drawing.Color]::FromArgb(23,35,44))
$bg.DrawImage($area,0,0,1245,675)
$font=[Drawing.Font]::new('Arial',14,[Drawing.FontStyle]::Bold)
$brush=[Drawing.Brushes]::White
$patterns='TSTS','TTST','TTSS','TSTS','STST','STTS','TSTS'
for($i=0;$i -lt 7;$i++){
 $path=[Drawing.Drawing2D.GraphicsPath]::new()
 foreach($j in 0..3){
  $s=@($tops[$i],$sides[$i+1],$bottoms[$i],$sides[$i])[$j]
  [Drawing.PointF[]]$points=Get-SeamPoints $s
  if($j -ge 2){[array]::Reverse($points)}
  $path.AddCurve($points,[float]0.46)
 }
 $path.CloseFigure()
 $cx=[int]($path.GetBounds().X+$path.GetBounds().Width/2)
 $tile=[Drawing.Bitmap]::new(164,184)
 $g=[Drawing.Graphics]::FromImage($tile)
 $g.TranslateTransform((82-$cx),-232)
 $g.SetClip($path)
 $g.DrawImage($area,0,0,830,450)
 $g.Dispose()
 $id='D'+($i+1)
 $tile.Save((Join-Path $Output "$id.png"),[Drawing.Imaging.ImageFormat]::Png)
 $bg.DrawImageUnscaled($tile,(14+176*$i),687)
 $bg.DrawString($id,$font,$brush,(74+176*$i),872)
 $bg.DrawString($patterns[$i],$font,$brush,(61+176*$i),902)
 $bg.DrawString($id,$font,[Drawing.Brushes]::Black,([int](1.5*$cx)-14),290)
 $tile.Dispose()
 $path.Dispose()
}
$bg.DrawString('Clockwise from top     T = tab     S = socket      |      D1-D7 are photo labels only',$font,$brush,28,941)
$bg.Dispose()
$board.Save((Join-Path $Output 'Overview.png'),[Drawing.Imaging.ImageFormat]::Png)
$board.Dispose()
$area.Dispose()
$font.Dispose()
